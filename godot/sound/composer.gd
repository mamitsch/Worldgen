class_name Composer
extends RefCounted
## Writes the music of the game. The same seed gives the same piece, so a town keeps its melody and nothing of it has to be downloaded.
##
## A tune has 16 bars: a phrase that stays open, the same that closes, another one higher up, and the first again. It moves by steps in one of the
## old modes of five notes, a lead instrument plays it over plucked chords, and larger places have more players. By night a town plays its tune
## slowly and almost alone.

class Score:
	var notes: Array = []               # [seconds, instrument of ``data/sound.json``, midi note or 0, loudness up to 1], in order
	var length := 0.0                   # seconds until it may begin again
	var pause := 0.0                    # ... after so many seconds of silence


const MODES := {"gong": [0, 2, 4, 7, 9], "shang": [0, 2, 5, 7, 10], "jue": [0, 3, 5, 8, 10], "zhi": [0, 2, 5, 7, 9], "yu": [0, 3, 5, 7, 10], "in": [0, 1, 5, 7, 8]}
const RANGES := {"zither": [57, 84], "harp": [52, 82], "flute": [70, 89], "xiao": [55, 76], "ocarina": [67, 86], "fiddle": [61, 82]}
const BLOWN := {"flute": [0.62, 1.3], "xiao": [0.75, 1.5], "ocarina": [0.6, 1.25], "fiddle": [0.7, 1.35]}      # up to so many seconds the short and the middle tone
const STYLES := {
	"human": {"leads": [["zither", "flute"], ["flute", "zither"], ["fiddle", "zither"], ["zither", "fiddle"]], "under": ["zither", "harp"], "modes": ["gong", "zhi", "shang"], "metre": [4, 4, 3], "tempo": [74, 94], "beat": "light"},
	"elf": {"leads": [["flute", "harp"], ["harp", "flute"], ["ocarina", "harp"]], "under": ["harp"], "modes": ["gong", "zhi"], "metre": [3, 3, 4], "tempo": [68, 86], "beat": "bells"},
	"dwarf": {"leads": [["xiao", "zither"], ["fiddle", "xiao"], ["zither", "xiao"]], "under": ["zither"], "modes": ["yu", "shang"], "metre": [4], "tempo": [62, 78], "beat": "heavy"},
	"yao": {"leads": [["xiao", "zither"], ["fiddle", "zither"], ["flute", "xiao"], ["zither", "xiao"]], "under": ["zither"], "modes": ["yu", "jue", "in"], "metre": [4, 4, 3], "tempo": [80, 104], "beat": "skins"},
	"merry": {"leads": [["ocarina", "zither"], ["ocarina", "harp"], ["flute", "ocarina"]], "under": ["harp", "zither"], "modes": ["gong", "zhi", "shang"], "metre": [4], "tempo": [98, 116], "beat": "wood"},
	"wild": {"leads": [["fiddle", "xiao"], ["xiao", "fiddle"], ["zither", "fiddle"]], "under": ["zither"], "modes": ["yu", "in", "jue"], "metre": [4], "tempo": [88, 108], "beat": "skins"}}
const MERRY := ["gnome", "hobbit", "faerie", "trynnie", "munk"]
const WILD := ["goblin", "kobold", "rapax", "gorlak", "animal_people", "serpent_man", "amphibian_man", "lizardman"]

# the lengths of the notes of a bar, in beats
const BARS := {4: [[1, 1, 2], [2, 1, 1], [1.5, 0.5, 2], [1, 0.5, 0.5, 2], [2, 2], [3, 1], [1, 1, 1, 1], [1.5, 0.5, 1, 1], [0.5, 0.5, 1, 2], [1, 1.5, 0.5, 1]],
	3: [[1, 1, 1], [2, 1], [1.5, 0.5, 1], [1, 2], [0.5, 0.5, 1, 1], [1, 0.5, 0.5, 1]]}
const ENDS := {4: [[4], [1, 3], [1, 1, 2]], 3: [[3], [1, 2]]}
# plucked chords: [beat, 0 root, 1 fifth, 2 octave, 3 the tone above]
const PLUCKS := {4: [[[0, 0], [1, 1], [2, 2], [3, 1]], [[0, 0], [0.5, 1], [1, 2], [1.5, 1], [2, 3], [2.5, 2], [3, 1], [3.5, 2]], [[0, 0], [1.5, 1], [2, 2], [3, 1]], [[0, 0], [2, 1], [2.5, 2], [3, 3]], [[0, 0], [1, 2], [2, 1], [3, 2], [3.5, 3]]],
	3: [[[0, 0], [1, 1], [2, 2]], [[0, 0], [1, 2], [1.5, 1], [2, 2]], [[0, 0], [0.5, 1], [1, 2], [1.5, 3], [2, 2], [2.5, 1]]]}
# what is struck in a bar: [beat, instrument, loudness]
const BEATS := {
	"light": [[[1, "wood", 0.4], [3, "wood", 0.55]], [[0, "frame_dry", 0.4], [2, "wood", 0.5], [3.5, "wood", 0.3]]],
	"bells": [[[0, "bell", 0.3]], [[2, "claves", 0.22], [0, "bell", 0.24]]],
	"heavy": [[[0, "drum", 0.5], [2, "wood_low", 0.5], [3, "wood_low", 0.35]], [[0, "frame", 0.5], [1, "wood_low", 0.3], [2, "frame", 0.4], [3, "wood_high", 0.35]]],
	"skins": [[[0, "frame", 0.5], [1.5, "frame_dry", 0.4], [2, "rim", 0.4], [3, "frame_dry", 0.45], [3.5, "rim", 0.25]], [[0, "tom", 0.45], [1, "rim", 0.35], [2, "tom_high", 0.35], [2.5, "rim", 0.25], [3, "rim", 0.35]]],
	"wood": [[[0, "wood_low", 0.45], [1, "wood_high", 0.35], [2, "wood_low", 0.4], [2.5, "wood_high", 0.25], [3, "wood_high", 0.35]], [[0, "frame_dry", 0.45], [1, "wood", 0.4], [2, "frame_dry", 0.4], [3, "wood", 0.4], [3.5, "claves", 0.25]]]}
# sixteen steps of a bar in a fight: x loud, o soft
const WAR := {"drum_big": ["x.....x.x.......", "x..x....x..x....", "x.......x.x...x."], "tom": ["....x..o....x.oo", "..o.x...o.o.x...", "....x.......x.xx"],
	"frame_dry": ["x.oox.oox.oox.oo", "xoo.xoo.xoo.xoxo", "x.o.xoo.x.o.xooo"], "rim": ["....o.......o...", "..o...o...o...o.", "............x..."]}
const RIFFS := [[0, 0, 3, 0, 4, 3, 0, 2], [0, 5, 0, 4, 0, 3, 4, 2], [0, 0, 5, 4, 0, 0, 3, 2], [0, 2, 3, 0, 2, 3, 5, 4], [0, 0, 0, 3, 2, 0, 4, 3]]      # steps of the mode, an eighth each
# who plays in a dungeon, by its theme: voices of the motif, what lies below them, what is struck
const DEEP := {"": [["zither_bend", "xiao_long"], ["drone", "celli"], ["drum", "gong_soft"]],
	"crypt": [["xiao_long", "chime"], ["glass", "celli"], ["bell", "gong_soft"]], "dragon": [["zither_bend", "xiao_long"], ["drone", "drone"], ["drum_big", "gong"]],
	"magma": [["zither_bend", "zither"], ["drone", "celli"], ["drum_big", "scrape"]], "frost": [["chime", "harp"], ["glass", "glass"], ["bell", "gong_small"]],
	"hive": [["zither", "fiddle_mid"], ["celli", "drone"], ["rim", "wood"]], "storm": [["fiddle_long", "zither_roll"], ["celli", "drone"], ["drum", "cymbal"]],
	"vault": [["harp", "chime"], ["celli", "glass"], ["wood_low", "gong_small"]], "rift": [["glass", "chime"], ["drone", "glass"], ["scrape", "gong_soft"]],
	"den": [["zither_bend", "xiao_mid"], ["drone", "celli"], ["tom", "frame"]], "lair": [["xiao_long", "zither_bend"], ["celli", "drone"], ["drum", "gong_soft"]]}

var _rng: PyRandom
var _mode: Array
var _second := 0.7                      # seconds of a beat
var _score := Score.new()


func _init(keys: Array) -> void:
	_rng = Lattice.rng(["music"] + keys)


# -------------------------------------------------------- the places ----
static func style_of(race: String, people: String = "") -> String:
	for key: String in [race, people]:
		if STYLES.has(key):
			return key
		if key in MERRY:
			return "merry"
		if key in WILD:
			return "wild"
		if key.begins_with("half_") and STYLES.has(key.trim_prefix("half_")):
			return key.trim_prefix("half_")
	return "yao"


## The tune of a place. ``style``: see ``style_of``; ``size``: 1 for a village up to 3 for a city.
static func town(keys: Array, style: String, size: int, night: bool = false) -> Score:
	var c := Composer.new(keys)
	var s: Dictionary = STYLES[style]
	var leads: Array = c._rng.choice(s.leads)
	c._mode = MODES[c._rng.choice(s.modes)]
	var metre: int = c._rng.choice(s.metre)
	c._second = 60.0 / c._rng.uniform(s.tempo[0], s.tempo[1])
	var range_: Array = RANGES[leads[0]]
	var root := c._rng.randint(range_[0] + 4, maxi(range_[0] + 4, range_[1] - 16))
	var tune := c._tune(metre)
	var chords := c._chords(tune, metre)
	var under: String = c._rng.choice(s.under)
	var plucks: Array = c._rng.choice(PLUCKS[metre])
	var beats: Array = c._rng.choice(BEATS[s.beat])
	if night:
		c._second *= 1.22
		var at := c._under("harp" if under == "harp" else "zither", root, chords, [[0, 0], [metre / 2.0, 1]], metre, 0.0, 0.34)
		c._lead("xiao" if leads[0] != "zither" else "zither", root, tune, 0.0, 0.5)
		return c._close(at + 4 * c._second, root, 24.0)
	var at := c._flourish(under, root, metre)
	for k in range(1 + mini(size, 2)):
		var alone := k == 0
		var name: String = leads[k % 2]
		if size > 1 and not alone:
			c._strike(beats, metre, at, 16)
		if size > 2 and k == 2:                               # all together: the second voice an octave below
			c._lead(leads[1], root - 12 if RANGES[leads[1]][0] <= root - 14 else root, c._thinned(tune), at, 0.42)
		c._lead(name, root, tune, at, 0.8)
		at = c._under(under, root, chords, PLUCKS[metre][0] if alone and size == 1 else plucks, metre, at, 0.46)
	return c._close(at, root, 16.0)


## Music of a fight: ``fury`` 0 for a common one, 1 for a boss or a host.
static func battle(keys: Array, fury: int = 0) -> Score:
	var c := Composer.new(["battle"] + keys)
	c._mode = MODES[c._rng.choice(["yu", "in", "yu", "jue"])]
	c._second = 60.0 / (c._rng.uniform(126, 138) + 12 * fury)
	var root := c._rng.randint(49, 54)
	var bar := 4 * c._second
	var at := 0.0
	c._add(at, "gong" if fury else "gong_small", 0, 0.8)
	c._add(at, "drum_roll", 0, 0.7)
	at += 2 * bar
	var riffs := [c._rng.choice(RIFFS), c._rng.choice(RIFFS)]
	var tune := c._tune(4)
	var chords := c._chords(tune, 4)
	var lead: String = c._rng.choice(["fiddle", "flute", "xiao"])
	var high := root + 12
	while high < RANGES[lead][0] + 4:
		high += 12
	var steps := {}
	for name: String in WAR:
		steps[name] = c._rng.choice(WAR[name])
	for part in range(4):                                    # the riff alone, the tune over it, drums, the tune with everybody
		for b in range(16 if part % 2 else 4 if part == 2 else 8):
			var t := at + b * bar
			for name: String in steps:
				if (part == 0 and b < 4 and name == "tom") or (name == "rim" and part == 0):
					continue
				for i in range(16):
					var sign_: String = steps[name][i]
					if sign_ != ".":
						c._add(t + i * bar / 16, "frame_dry2" if name == "frame_dry" and i % 4 == 0 else name, 0, {"drum_big": 0.95, "tom": 0.6, "frame_dry": 0.42, "rim": 0.4}[name] * (1.0 if sign_ == "x" else 0.6))
			if b % 4 == 3:                                       # drums lead over
				for i in range(4):
					c._add(t + (12 + i) * bar / 16, "tom_high" if i < 2 else "tom", 0, 0.45 + 0.1 * i)
			if part == 2:
				if b == 3:
					c._add(t - bar * 0.1, "cymbal_rise", 0, 0.7)
				continue
			var from: int = chords[b % 16] if part % 2 else 0
			for i in range(8):
				var step: int = riffs[(b / 2) % 2][i]
				c._add(t + i * bar / 8, "zither", c._note(root, from + step) if step else c._note(root - 12, from), (0.62 if i % 4 == 0 else 0.46) * (0.8 if part % 2 else 1.0))
			if b % 2 == 0:
				c._add(t, "celli", c._note(root - 12, from), 0.7)
				if fury or part == 3:
					c._add(t, "celli", c._fifth(root - 12, from), 0.5)
			if b % 8 == 0:
				c._add(t, "gong" if fury else "cymbal", 0, 0.55)
		if part % 2:
			c._lead(lead, high, tune, at, 0.85)
			if part == 3 and fury:
				c._lead("zither", high - 12 if high - 12 > 56 else high, c._thinned(tune), at, 0.5)
		at += bar * (16 if part % 2 else 4 if part == 2 else 8)
	return c._end(at, 0.0)


## Music below the ground. ``theme``: of the dungeon; each has a motif of its own that comes back in ever new ways.
static func dungeon(keys: Array, theme: String) -> Score:
	var c := Composer.new(["dungeon"] + keys)
	var who: Array = DEEP.get(theme, DEEP[""])
	c._mode = MODES[c._rng.choice(["in", "jue", "yu", "in"])]
	c._second = c._rng.uniform(0.85, 1.05)
	var root := c._rng.randint(49, 54)
	var motif := [[c._rng.choice([1.5, 2.0]), c._rng.choice([0, 3, 5])]]
	for _k in range(c._rng.randint(3, 4)):
		motif.append([c._rng.choice([1.0, 1.5, 2.0, 3.0]), clampi(motif[-1][1] + c._rng.choice([-2, -1, -1, 1, 1, 2]), -1, 7)])
	motif[-1] = [4.0, c._rng.choice([0, 1])]
	var end := 100.0
	var t := 0.0
	while t < end:                                            # what never quite stops
		var low: String = who[1][int(t / 5) % 2]
		c._add(t, low, root - 12 if low != "glass" else root + 24 + (c._mode[3] - 12 if c._rng.random() < 0.4 else 0), 0.8)
		if low == "celli" and c._rng.random() < 0.5:
			c._add(t + 0.2, "celli", c._fifth(root - 12, 0), 0.5)
		t += 5.0 if low != "celli" else 3.1
	t = 6.0
	while t < end - 14:
		var name: String = who[0][0 if c._rng.random() < 0.6 else 1]
		var up := 12 if name in ["zither", "zither_bend", "xiao_mid", "xiao_long"] else 24
		var part: Array = motif if c._rng.random() < 0.6 else motif.slice(0, 3) if c._rng.random() < 0.6 else motif.slice(-3)
		var shift: int = c._rng.choice([0, 0, 0, 2, -1])
		for n: Array in part:
			c._add(t + c._rng.uniform(0, 0.05), name, c._note(root + up, n[1] + shift), c._rng.uniform(0.65, 0.85))
			t += n[0] * c._second
		t += c._rng.uniform(5, 10)
	t = c._rng.uniform(8, 14)
	while t < end - 6:
		if c._rng.random() < 0.65:
			for k in range(c._rng.choice([2, 2, 3])):
				c._add(t + k * 0.55, who[2][0], 0, 0.7 - 0.14 * k)
		else:
			c._add(t, who[2][1], 0, 0.75)
		t += c._rng.uniform(7, 14)
	return c._end(end, 0.0)


## Music of natural caves: drops of sound and a flute from far away.
static func cave(keys: Array) -> Score:
	var c := Composer.new(["cave"] + keys)
	c._mode = MODES[c._rng.choice(["jue", "yu", "shang"])]
	c._second = 1.0
	var root := c._rng.randint(50, 55)
	var end := 90.0
	var t := 0.0
	while t < end - 4:
		c._add(t, "glass", root + 24 + c._rng.choice([0, 0, c._mode[3], c._mode[1]]), 0.95)
		t += c._rng.uniform(5, 8)
	t = 2.0
	while t < end - 5:
		var d := c._rng.randint(5, 11)
		c._add(t, "chime", c._note(root + 12, d), c._rng.uniform(0.5, 0.75))
		if c._rng.random() < 0.35:
			c._add(t + c._rng.uniform(0.3, 0.7), "chime", c._note(root + 12, d + c._rng.choice([-2, 2, 3])), c._rng.uniform(0.35, 0.55))
		t += c._rng.uniform(2.5, 6.5)
	t = 9.0
	while t < end - 14:
		var d: int = c._rng.choice([0, 2, 3])
		for k in range(c._rng.randint(2, 4)):
			c._add(t, "xiao_long" if k % 2 == 0 else "xiao_mid", c._note(root + 12, d), c._rng.uniform(0.65, 0.85))
			d = clampi(d + c._rng.choice([-2, -1, 1, 1]), -2, 5)
			t += 2.2 if k % 2 == 0 else 1.2
		t += c._rng.uniform(12, 18)
	return c._end(end, 6.0)


## A few notes for what has just happened: "won", "lost", "fled", "level", "found", "stone".
static func sting(what: String) -> Score:
	var c := Composer.new(["sting", what])
	var play := func(rows: Array) -> void:
		for r: Array in rows:
			c._add(r[0], r[1], r[2], r[3])
	match what:
		"won":
			play.call([[0, "drum_big", 0, 0.9], [0, "gong_small", 0, 0.5], [0, "zither", 57, 0.6], [0.02, "zither", 64, 0.6], [0.0, "zither", 69, 0.7], [0.22, "zither", 71, 0.7], [0.44, "zither", 74, 0.75], [0.66, "zither", 76, 0.8],
				[0.88, "zither_roll", 81, 0.8], [0.88, "flute_long", 81, 0.7], [0.88, "drum_big", 0, 0.8], [0.9, "harp", 45, 0.7], [0.95, "harp", 57, 0.6]])
		"lost":
			play.call([[0, "gong", 0, 0.8], [0.3, "xiao_long", 69, 0.7], [1.9, "xiao_mid", 65, 0.65], [2.9, "xiao_mid", 64, 0.6], [3.9, "xiao_long", 57, 0.6], [0, "celli", 45, 0.7], [3.4, "celli", 38, 0.7], [3.9, "drum", 0, 0.6]])
		"fled":
			play.call([[0, "drum", 0, 0.6], [0.18, "drum", 0, 0.5], [0.36, "drum", 0, 0.4], [0.1, "zither", 71, 0.6], [0.25, "zither", 67, 0.55], [0.4, "zither", 64, 0.5], [0.6, "zither_bend", 59, 0.5]])
		"level":
			play.call([[0, "harp", 57, 0.6], [0.11, "harp", 64, 0.6], [0.22, "harp", 69, 0.65], [0.33, "harp", 73, 0.65], [0.44, "harp", 76, 0.7], [0.58, "chime", 81, 0.7], [0.58, "bell", 0, 0.5]])
		"found":
			play.call([[0, "zither", 69, 0.6], [0.12, "zither", 74, 0.65], [0.26, "zither_bend", 76, 0.7]])
		"stone":
			play.call([[0, "gong_soft", 0, 1.0], [0.1, "glass", 76, 1.0], [0.3, "chime", 69, 0.85], [0.7, "chime", 76, 0.85], [1.1, "chime", 81, 0.8]])
	return c._end(c._score.notes[-1][0] + 1.6, 0.0)


# --------------------------------------------------------- the tune ----
## Sixteen bars, one after the other: each a list of [beats, step of the mode].
func _tune(metre: int) -> Array:
	var some := func() -> Array: return _rng.choice(BARS[metre])
	var first: Array = some.call()
	var second: Array = some.call()
	var ends: Array = [_rng.choice(ENDS[metre]), _rng.choice(ENDS[metre])]
	var open := 3 if _mode[3] == 7 else 2                    # the fifth, or the fourth where the mode has none
	var a := _line([first, second], _rng.choice([0, 2, 3]), _rng.choice([1, 2, 3, 4]))
	var asks := _line([some.call(), ends[0]], a[1][-1][1], open)
	var answers := _line([some.call(), ends[0]], a[1][-1][1], 0)
	var b := _line([some.call(), first], 5, _rng.choice([4, 5, 6]), 3, 8)
	var down: int = _rng.choice([-1, -2])
	var again := b.map(func(bar: Array) -> Array: return bar.map(func(n: Array) -> Array: return [n[0], n[1] + down]))
	var other := _line([some.call(), ends[1]], b[1][-1][1], open, 0, 7)
	var home := _line([some.call(), [float(metre)]], a[1][-1][1], 0)
	return a + asks + a + answers + b + (again if _rng.random() < 0.5 else other) + a + home


## Bars with the given lengths of notes: from a step near ``from`` to ``to``, mostly by neighbours, and back after a leap.
func _line(bars: Array, from: int, to: int, low: int = -2, high: int = 6) -> Array:
	var count := 0
	for bar: Array in bars:
		count += bar.size()
	var way: Array[int] = [clampi(from, low, high)]
	var last := 0
	while way.size() < count:
		var left := count - way.size()
		var d: int = _rng.weighted([-3, -2, -1, 0, 1, 2, 3], [2, 10, 34, 8, 34, 10, 2])
		if absi(last) > 1:                                       # after a leap back by a step
			d = -signi(last)
		var gap := to - way[-1]
		if absi(gap) >= left * 1.5:                              # time to go home
			d = signi(gap) * mini(2, absi(gap))
		var next := way[-1] + d
		if next < low or next > high:
			next = way[-1] - d
		way.append(clampi(next, low, high))
		last = d
	way[-1] = to
	if count > 1 and absi(way[-2] - to) > 2 or count > 1 and way[-2] == to:
		way[-2] = to + (1 if way[-2] >= to else -1)
	var out := []
	var i := 0
	for bar: Array in bars:
		var notes := []
		for length: float in bar:
			notes.append([length, way[i]])
			i += 1
		out.append(notes)
	return out


## The step on which the chord of each bar stands: the one that goes best with its notes.
func _chords(tune: Array, metre: int) -> Array:
	const FITS := {0: 3.0, 7: 2.5, 3: 1.6, 4: 1.6, 8: 1.0, 9: 1.2, 5: 0.6, 2: 0.0, 10: 0.2, 1: -3.0, 6: -2.0, 11: -2.0}
	var out := []
	for b in range(tune.size()):
		var best := 0
		var most := -INF
		for r in range(5):
			if (_mode[r] + 7) % 12 not in _mode and r != 0:
				continue
			var sum := 0.9 * metre if r == 0 else 0.0
			var at := 0.0
			for n: Array in tune[b]:
				sum += FITS[posmod(_note(0, n[1]) - _mode[r], 12)] * n[0] * (1.6 if at == 0 else 1.0)
				at += n[0]
			if out and out[-1] == r and b % 4 == 2:                  # not the same for too long
				sum -= 0.8 * metre
			if sum > most:
				most = sum
				best = r
		out.append(0 if b == tune.size() - 1 else best)
	return out


# ------------------------------------------------------ the players ----
func _note(root: int, step: int) -> int:
	return root + 12 * floori(step / 5.0) + _mode[posmod(step, 5)]


## The fifth above a step, or the fourth if the mode has only that.
func _fifth(root: int, step: int) -> int:
	var n := _note(root, step)
	for d: int in [7, 5, 8]:
		if posmod(n + d - root, 12) in _mode:
			return n + d
	return n + 12


func _add(at: float, name: String, note: int, loud: float) -> void:
	_score.notes.append([maxf(at, 0.0), name, note, clampf(loud, 0.05, 1.0)])


## The octave in which an instrument reaches most of a tune.
func _fit(name: String, root: int, tune: Array) -> int:
	var lowest := 99
	var highest := -99
	for bar: Array in tune:
		for n: Array in bar:
			lowest = mini(lowest, _note(root, n[1]))
			highest = maxi(highest, _note(root, n[1]))
	return root + 12 * roundi(((RANGES[name][0] + RANGES[name][1]) - (lowest + highest)) / 24.0)


func _inside(name: String, note: int) -> int:
	return note + 12 if note < RANGES[name][0] - 4 else note - 12 if note > RANGES[name][1] + 2 else note


## The tune on one instrument, with the small graces of a player.
func _lead(name: String, root: int, tune: Array, at: float, loud: float) -> void:
	root = _fit(name, root, tune)
	var t := at
	for b in range(tune.size()):
		var bar: Array = tune[b]
		var in_bar := 0.0
		for n: Array in bar:
			var length: float = n[0] * _second
			var note := _inside(name, _note(root, n[1]))
			var strong := loud * (1.0 if in_bar == 0 else 0.86) * (0.92 + 0.1 * sin(PI * (b % 4 + in_bar / 4) / 4)) * _rng.uniform(0.94, 1.04)
			var when := t + _rng.uniform(0, 0.014)
			if n[0] >= 1 and _rng.random() < (0.2 if in_bar == 0 else 0.1):      # touched from above
				_add(when, name, _inside(name, _note(root, n[1] + 1)), strong * 0.55)
				when += 0.085
			if BLOWN.has(name):
				_add(when, name if length < BLOWN[name][0] else name + "_mid" if length < BLOWN[name][1] else name + "_long", note, strong)
			elif name == "zither" and length > 1.5 and note > 58 and _rng.random() < 0.25:
				_add(when, "zither_roll", note, strong * 0.85)
			elif name == "zither" and length > 1.0 and note > 58 and _rng.random() < 0.6:
				_add(when, "zither_bend", note, strong)
			else:
				_add(when, name, note, strong)
				if length > 1.3 and _rng.random() < 0.4:             # the octave answers
					_add(when + _second, name, note - 12, strong * 0.5)
			t += length
			in_bar += n[0]


## Plucked chords below the tune. Returns when they are over.
func _under(name: String, root: int, chords: Array, plucks: Array, metre: int, at: float, loud: float) -> float:
	var low := root
	while low > 56:
		low -= 12
	while low < 44:
		low += 12
	for b in range(chords.size()):
		var t := at + b * metre * _second
		var base := _note(low, chords[b]) - (12 if _note(low, chords[b]) > 60 else 0)
		var tones := [base, _fifth(low, chords[b]) + base - _note(low, chords[b]), base + 12, _note(low, chords[b] + 1) + 12 + base - _note(low, chords[b])]
		if b == chords.size() - 1:
			for i in range(3):
				_add(t + i * 0.12, name, tones[i], loud)
			continue
		for p: Array in plucks:
			_add(t + p[0] * _second + _rng.uniform(0, 0.012), name, tones[p[1]], loud * (1.15 if p[0] == 0 else 0.85) * _rng.uniform(0.92, 1.05))
	return at + chords.size() * metre * _second


func _strike(beats: Array, metre: int, at: float, bars: int) -> void:
	for b in range(bars):
		if b % 8 == 7:                                           # breathes at the end of a line
			continue
		for s: Array in beats:
			if s[0] < metre:
				_add(at + (b * metre + s[0]) * _second, s[1], 0, s[2] * _rng.uniform(0.88, 1.06))


## Every bar only its first note, held: a second voice.
func _thinned(tune: Array) -> Array:
	return tune.map(func(bar: Array) -> Array:
		var whole := 0.0
		for n: Array in bar:
			whole += n[0]
		return [[whole, bar[0][1]]])


## Runs up the mode before the tune begins. Returns when it does.
func _flourish(name: String, root: int, metre: int) -> float:
	var low := root - 12 if root > 62 else root
	for i in range(8):
		_add(0.1 + i * 0.105 + 0.004 * i * i, name, _note(low, i), 0.34 + 0.02 * i)
	return metre * _second * ceilf(1.5 / (metre * _second))


func _close(at: float, root: int, pause: float) -> Score:
	var low := root - 12 if root > 60 else root
	for i in range(3):
		_add(at + i * 0.16, "harp", [low, low + 7 if 7 in _mode else low + 5, low + 12][i], 0.4)
	return _end(at + 3.5, pause)


func _end(at: float, pause: float) -> Score:
	_score.notes.sort_custom(func(a: Array, b: Array) -> bool: return a[0] < b[0])
	_score.length = at
	_score.pause = pause
	return _score
