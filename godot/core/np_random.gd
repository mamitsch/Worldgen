class_name NpRandom
extends RefCounted
## numpy's default random numbers (PCG64), so that a seed gives the same ones as ``np.random.default_rng``.
##
## The state has 128 bits, kept as two halves. It can be moved ahead by any number of draws at once, see ``Jump``.

const A_HI := 0x2360ED051FC65DA4
const A_LO := 0x4385DF649FCCF645
const LOW32 := 0xFFFFFFFF
const TOP := -9223372036854775808       # flips the sign, to compare as if unsigned
const UNIT := 9007199254740992.0

var hi := 0
var lo := 0
var _c_hi := 0                          # the odd number added on each step
var _c_lo := 0
var _spare := -1                        # the unused half of a draw of 32 bits


func _init(seed_value: int = 0) -> void:
	var s := _spread(seed_value)
	_c_hi = (s[2] << 1) | ((s[3] >> 63) & 1)
	_c_lo = (s[3] << 1) | 1
	hi = _c_hi
	lo = _c_lo
	_add(s[0], s[1])
	_step()


## numpy's SeedSequence: four words of 64 bits out of one.
static func _spread(seed_value: int) -> PackedInt64Array:
	var pool := PackedInt64Array([seed_value & LOW32, (seed_value >> 32) & LOW32, 0, 0])
	var k := 0x43B0D7E5
	for i in range(4):
		var v := pool[i] ^ k
		k = (k * 0x931E8875) & LOW32
		v = (v * k) & LOW32
		pool[i] = v ^ (v >> 16)
	for from in range(4):
		for to in range(4):
			if from != to:
				var v := pool[from] ^ k
				k = (k * 0x931E8875) & LOW32
				v = (v * k) & LOW32
				v ^= v >> 16
				v = (0xCA01F9DD * pool[to] - 0x4973F715 * v) & LOW32
				pool[to] = v ^ (v >> 16)
	var words := PackedInt64Array()
	k = 0x8B51F9DD
	for i in range(8):
		var v := pool[i % 4] ^ k
		k = (k * 0x58F38DED) & LOW32
		v = (v * k) & LOW32
		words.append(v ^ (v >> 16))
	return PackedInt64Array([words[0] | words[1] << 32, words[2] | words[3] << 32, words[4] | words[5] << 32, words[6] | words[7] << 32])


## The upper 64 bits of the product of two unsigned numbers.
static func _high(a: int, b: int) -> int:
	var a1 := (a >> 32) & LOW32
	var a0 := a & LOW32
	var b1 := (b >> 32) & LOW32
	var b0 := b & LOW32
	var low := ((a0 * b0) >> 32) & LOW32
	var m := a1 * b0 + low                                  # fits into 64 bits, unsigned
	var n := a0 * b1 + (m & LOW32)
	return a1 * b1 + ((m >> 32) & LOW32) + ((n >> 32) & LOW32)


func _add(b_hi: int, b_lo: int) -> void:
	lo += b_lo
	hi += b_hi + int((lo ^ TOP) < (b_lo ^ TOP))


func _step() -> void:
	var h := _high(lo, A_LO) + lo * A_HI + hi * A_LO
	lo *= A_LO
	hi = h
	_add(_c_hi, _c_lo)


static func _mixed(s_hi: int, s_lo: int) -> int:
	var v := s_hi ^ s_lo
	var turn := (s_hi >> 58) & 63
	return v if turn == 0 else ((v >> turn) & ((1 << (64 - turn)) - 1)) | (v << (64 - turn))


func word() -> int:
	_step()
	return _mixed(hi, lo)


func random() -> float:
	return ((word() >> 11) & 0x1FFFFFFFFFFFFF) / UNIT


func _half() -> int:
	if _spare >= 0:
		var out := _spare
		_spare = -1
		return out
	var v := word()
	_spare = (v >> 32) & LOW32
	return v & LOW32


## A whole number from 0 to n - 1.
func below(n: int) -> int:
	if n <= 1:
		return 0
	var m := _half() * n
	if (m & LOW32) < n:
		var least := (LOW32 - (n - 1)) % n
		while (m & LOW32) < least:
			m = _half() * n
	return (m >> 32) & LOW32


## Many draws at once: a leap of so many steps from any state of a generator.
class Jump:
	var a_hi := 0
	var a_lo := 1
	var c_hi := 0
	var c_lo := 0


## The leaps of 1, 2 ... n times ``each`` steps.
func jumps(n: int, each: int = 1) -> Array[Jump]:
	var one := Jump.new()
	var base := Jump.new()
	base.a_hi = A_HI
	base.a_lo = A_LO
	base.c_hi = _c_hi
	base.c_lo = _c_lo
	var k := each
	while k > 0:
		if k & 1:
			one = _after(one, base)
		base = _after(base, base)
		k >>= 1
	var out: Array[Jump] = []
	var last := Jump.new()
	for _i in range(n):
		last = _after(last, one)
		out.append(last)
	return out


## First the leap ``p``, then ``q``.
static func _after(p: Jump, q: Jump) -> Jump:
	var out := Jump.new()
	out.a_lo = p.a_lo * q.a_lo
	out.a_hi = _high(p.a_lo, q.a_lo) + p.a_lo * q.a_hi + p.a_hi * q.a_lo
	var low := p.c_lo * q.a_lo
	out.c_lo = low + q.c_lo
	out.c_hi = _high(p.c_lo, q.a_lo) + p.c_lo * q.a_hi + p.c_hi * q.a_lo + q.c_hi + int((out.c_lo ^ TOP) < (low ^ TOP))
	return out


func leap(j: Jump) -> void:
	var low := lo * j.a_lo
	hi = _high(lo, j.a_lo) + lo * j.a_hi + hi * j.a_lo + j.c_hi
	lo = low + j.c_lo
	hi += int((lo ^ TOP) < (low ^ TOP))


## The number ``random`` would give at the end of two leaps, without moving. ``far`` may be null.
func peek(far: Jump, near: Jump) -> float:
	var h := hi
	var l := lo
	if far != null:
		leap(far)
	leap(near)
	var out := ((_mixed(hi, lo) >> 11) & 0x1FFFFFFFFFFFFF) / UNIT
	hi = h
	lo = l
	return out
