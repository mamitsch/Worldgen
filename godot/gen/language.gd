class_name Language
extends RefCounted
## The tongue of a people: every name has a native form and a meaning. See ``worldgen/language.py``.

var key := ""
var name := ""
var _seed := 0
var _own: Dictionary                    # the sounds spoken now
var _old: Dictionary                    # ... and those the numbers are drawn for, so that names never change a history
var _roots := {}
var _taken := {}

static var _all: Dictionary


static func words() -> Dictionary:
	if _all.is_empty():
		_all = Tables.of("peoples")
	return _all


func _init(world_seed: int, race: String) -> void:
	_seed = world_seed
	key = race
	_old = words().sounds.get(race, words().sound)
	_own = words().eastern.get(race, _old)
	name = capital(word(Lattice.rng([_seed, "lang-name", key])))


## First letter large, all others small.
static func capital(text: String) -> String:
	return text.left(1).to_upper() + text.substr(1).to_lower()


func _syllable(rng: PyRandom, last: bool) -> String:
	if is_same(_own, _old):
		return _sound(_old, rng, last)
	var own := rng.copy()
	_sound(_old, rng, last)
	return _sound(_own, own, last)


static func _sound(p: Dictionary, rng: PyRandom, last: bool) -> String:
	var coda: String = rng.choice(p.codas) if rng.random() < (p.coda_chance if last else 0.15) else ""
	var onset: String = rng.choice(p.onsets)
	var vowel: String = rng.choice(p.vowels)
	return onset + vowel + ("" if p.open and vowel.length() > 1 else coda)


## A word without a meaning.
func word(rng: PyRandom, syllables: int = 0) -> String:
	var n: int = syllables if syllables else rng.choice([2, 2, 3])
	var out := ""
	for i in range(n):
		out += _syllable(rng, i == n - 1)
	return out


func root(concept: String) -> String:
	if not _roots.has(concept):
		var w := ""
		for salt in range(50):
			var rng := Lattice.rng([_seed, "lang", key, concept, salt])
			w = word(rng, rng.choice([1, 1, 2]))
			if not _taken.has(w):
				break
		_taken[w] = true
		_roots[concept] = w
	return _roots[concept]


static func _cap(text: String, joiner: String) -> String:
	if joiner == "-":
		return "-".join(Array(text.split("-")).map(capital))
	return text.left(1).to_upper() + text.substr(1)


## [native word, meaning] of a chain of concepts.
func compound(concepts: Array) -> Array:
	var joiner: String = _own.joiner
	var parts := concepts.map(root)
	var out: String = parts[0]
	for k in range(1, parts.size()):
		var part: String = parts[k]
		if joiner == "" and out.right(1) == part.left(1) and part.length() > 1:
			part = part.substr(1)
		out += joiner + part
	return [_cap(out, joiner), capital("".join(concepts))]


func person(rng: PyRandom) -> Array:
	var t := words()
	if rng.random() < 0.65:
		var first: String = rng.choice(t.quality + t.nature)
		return compound([first, rng.choice(t.person)])
	var c: String = rng.choice(t.nature + t.person)
	return [_cap(root(c) + _syllable(rng, true), ""), capital(c)]


func clan(rng: PyRandom) -> Array:
	var first: String = rng.choice(words().nature)
	return compound([first, rng.choice(words().person)])


const PLACES := {"fortress": ["hold", "gate", "watch", "wall", "tower"], "temple": ["hall", "well", "rest", "spire"], "precursor_vault": ["vault", "spire", "gate", "well"],
	"farm": ["field", "stead", "garden", "meadow", "croft"], "mine": ["pit", "delve", "shaft", "lode", "deep"]}


func place(rng: PyRandom, landscape: String = "", kind: String = "") -> Array:
	var t := words()
	var first: String = rng.choice(t.landscape.get(landscape, []) + t.quality.slice(0, 8)) if landscape else rng.choice(t.quality + t.nature)
	return compound([first, rng.choice(PLACES.get(kind, t.place))])


func deity(rng: PyRandom, sphere: String) -> Array:
	var called := _cap(word(rng), "")
	var first: String = rng.choice(words().spheres.get(sphere, ["old"]))
	return [called, "the %s %s" % [capital(first), rng.choice(words().epithet)]]


func thing(rng: PyRandom, kind: String, hints: Array = []) -> Array:
	var t := words()
	var first: String = rng.choice(hints) if hints and rng.random() < 0.7 else rng.choice(t.quality + t.nature)
	return compound([first, rng.choice(t.object.get(kind, t.person))])
