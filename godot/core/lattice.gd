class_name Lattice
extends RefCounted
## Hashes and smooth noise, bit for bit those of ``worldgen/core.py``.
##
## GDScript has signed 64-bit integers only. Products wrap around as unsigned ones do; for ``>>`` the sign has to be
## masked away. The constants are the unsigned ones of the Python code, written as signed numbers.

const C1 := -7046029254386353131   # 0x9E3779B97F4A7C15
const C2 := -4417276706812531889   # 0xC2B2AE3D27D4EB4F
const C3 := 1609587929392839161    # 0x165667B19E3779F9
const M1 := -49064778989728563     # 0xFF51AFD7ED558CCD
const M2 := -4265267296055464877   # 0xC4CEB9FE1A85EC53
const X1 := -4658895280553007687   # 0xBF58476D1CE4E5B9
const X2 := -7723592293110705685   # 0x94D049BB133111EB
const TOP31 := 0x7FFFFFFF          # what is left of 64 bits after >> 33
const UNIT := 9007199254740992.0


static func crc32(word: String) -> int:
	var c := 0xFFFFFFFF
	for b in word.to_utf8_buffer():
		c ^= b
		for _k in range(8):
			c = (c >> 1) ^ (0xEDB88320 if c & 1 else 0)
	return c ^ 0xFFFFFFFF


## A steady 64-bit hash of numbers and words.
static func mix(vals: Array) -> int:
	var h := C1
	for v in vals:
		var n: int = crc32(v) if v is String else int(v)
		h = (h ^ n) * X1
		h ^= (h >> 31) & 0x1FFFFFFFF
		h *= X2
		h ^= (h >> 29) & 0x7FFFFFFFF
	return h


static func rng(keys: Array) -> PyRandom:
	return PyRandom.new(mix(keys))


static func finish(h: int) -> float:
	h ^= (h >> 33) & TOP31
	h *= M1
	h ^= (h >> 33) & TOP31
	h *= M2
	h ^= (h >> 33) & TOP31
	return ((h >> 11) & 0x1FFFFFFFFFFFFF) / UNIT


## A number from 0 to 1 for a point of the integer lattice.
static func point(x: int, y: int, z: int, seed_value: int) -> float:
	return finish((x * C1) ^ (y * C2) ^ (z * C3) ^ seed_value)


static func noise3(x: float, y: float, z: float, seed_value: int, period_x: int = 0) -> float:
	var x0 := floorf(x)
	var y0 := floorf(y)
	var z0 := floorf(z)
	var f := x - x0
	var sx := f * f * (3 - 2 * f)
	f = y - y0
	var sy := f * f * (3 - 2 * f)
	f = z - z0
	var sz := f * f * (3 - 2 * f)
	var ix := int(x0)
	var ix1 := ix + 1
	if period_x:
		ix = posmod(ix, period_x)
		ix1 = posmod(ix1, period_x)
	var hx0 := ix * C1
	var hx1 := ix1 * C1
	var hy0 := int(y0) * C2
	var hy1 := (int(y0) + 1) * C2
	var hz := (int(z0) * C3) ^ seed_value
	var tx := 1 - sx
	var ty := 1 - sy
	var tz := 1 - sz
	var out := tx * ty * tz * finish(hx0 ^ hy0 ^ hz)
	out += sx * ty * tz * finish(hx1 ^ hy0 ^ hz)
	out += tx * sy * tz * finish(hx0 ^ hy1 ^ hz)
	out += sx * sy * tz * finish(hx1 ^ hy1 ^ hz)
	if sz == 0.0:
		return out
	hz = ((int(z0) + 1) * C3) ^ seed_value
	out += tx * ty * sz * finish(hx0 ^ hy0 ^ hz)
	out += sx * ty * sz * finish(hx1 ^ hy0 ^ hz)
	out += tx * sy * sz * finish(hx0 ^ hy1 ^ hz)
	out += sx * sy * sz * finish(hx1 ^ hy1 ^ hz)
	return out


## Octaves of noise, each half as strong and twice as fine, brought to about 0 to 1. ``seeds``: one for each octave.
static func fbm(x: float, y: float, z: float, seeds: PackedInt64Array, period_x: int = 0) -> float:
	var total := 0.0
	var amp := 1.0
	var freq := 1.0
	var norm := 0.0
	for s in seeds:
		total += amp * noise3(x * freq, y * freq, z * freq, s, int(period_x * freq))
		norm += amp
		amp *= 0.5
		freq *= 2.0
	return total / norm


static func octave_seeds(seed_value: int, octaves: int) -> PackedInt64Array:
	var out := PackedInt64Array()
	for o in range(octaves):
		out.append(mix([seed_value, o]))
	return out
