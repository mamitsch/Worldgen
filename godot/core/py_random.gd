class_name PyRandom
extends RefCounted
## Python's ``random.Random`` (Mersenne Twister), number for number.
##
## The world generator of the Python game draws its plates, names and rocks from it. Only the same numbers give the
## same world for the same seed, so this must not be replaced by Godot's own generator.

const N := 624
const M := 397
const LOW32 := 0xFFFFFFFF

var _state := PackedInt64Array()
var _index := N


func _init(seed_value: int = 0) -> void:
	# the seed counts as an unsigned 64-bit number, cut into words of 32 bits
	var key := PackedInt64Array([seed_value & LOW32])
	var high := (seed_value >> 32) & LOW32
	if high:
		key.append(high)
	_state.resize(N)
	_state[0] = 19650218
	for i in range(1, N):
		_state[i] = (1812433253 * (_state[i - 1] ^ (_state[i - 1] >> 30)) + i) & LOW32
	var i := 1
	var j := 0
	for _k in range(maxi(N, key.size())):
		_state[i] = ((_state[i] ^ ((_state[i - 1] ^ (_state[i - 1] >> 30)) * 1664525)) + key[j] + j) & LOW32
		i += 1
		j += 1
		if i >= N:
			_state[0] = _state[N - 1]
			i = 1
		if j >= key.size():
			j = 0
	for _k in range(N - 1):
		_state[i] = ((_state[i] ^ ((_state[i - 1] ^ (_state[i - 1] >> 30)) * 1566083941)) - i) & LOW32
		i += 1
		if i >= N:
			_state[0] = _state[N - 1]
			i = 1
	_state[0] = 0x80000000


## A second generator that goes on from the same place.
func copy() -> PyRandom:
	var other := PyRandom.new()
	other._state = _state.duplicate()
	other._index = _index
	return other


func _word() -> int:
	if _index >= N:
		for k in range(N):
			var y := (_state[k] & 0x80000000) | (_state[(k + 1) % N] & 0x7FFFFFFF)
			_state[k] = _state[(k + M) % N] ^ (y >> 1) ^ (0x9908B0DF if y & 1 else 0)
		_index = 0
	var v := _state[_index]
	_index += 1
	v ^= v >> 11
	v ^= (v << 7) & 0x9D2C5680
	v ^= (v << 15) & 0xEFC60000
	return v ^ (v >> 18)


## Python's ``getrandbits(48)``: the seed of another generator.
func seed48() -> int:
	var low := _word()
	return low | (_word() >> 16) << 32


func random() -> float:
	var a := _word() >> 5
	var b := _word() >> 6
	return (a * 67108864.0 + b) / 9007199254740992.0


## A whole number from 0 to n - 1.
func below(n: int) -> int:
	var bits := 0
	while n >> bits:
		bits += 1
	var r := _word() >> (32 - bits)
	while r >= n:
		r = _word() >> (32 - bits)
	return r


func randint(lo: int, hi: int) -> int:
	return lo + below(hi - lo + 1)


func uniform(lo: float, hi: float) -> float:
	return lo + (hi - lo) * random()


func choice(from: Variant) -> Variant:
	return from[below(from.size())]


func shuffle(items: Array) -> void:
	for i in range(items.size() - 1, 0, -1):
		var j := below(i + 1)
		var kept: Variant = items[i]
		items[i] = items[j]
		items[j] = kept


func sample(from: Array, k: int) -> Array:
	var n := from.size()
	var room := 21
	if k > 5:
		room += int(pow(4, ceil(log(k * 3) / log(4))))
	var out := []
	if n <= room:
		var pool := from.duplicate()
		for i in range(k):
			var j := below(n - i)
			out.append(pool[j])
			pool[j] = pool[n - i - 1]
	else:
		var taken := {}
		for i in range(k):
			var j := below(n)
			while taken.has(j):
				j = below(n)
			taken[j] = true
			out.append(from[j])
	return out


## One pick by weight, as ``random.choices(from, weights)[0]``.
func weighted(from: Array, weights: Array) -> Variant:
	var total := 0.0
	var sums := []
	for w in weights:
		total += w
		sums.append(total)
	var u := random() * total
	for i in range(from.size() - 1):
		if u < sums[i]:
			return from[i]
	return from[-1]
