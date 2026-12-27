class_name Names
extends RefCounted
## Names for rivers, regions and volcanoes, see ``worldgen/names.py``.

const ONSETS := 23
const VOWELS := 9
const CODAS := 12
const EAST_ONSET := ["b", "ch", "d", "f", "g", "h", "j", "k", "l", "m", "n", "q", "r", "s", "sh", "t", "w", "x", "y", "zh"]
const EAST_VOWEL := ["a", "a", "e", "i", "i", "o", "u", "ai", "ao", "ei", "ia"]
const EAST_CODA := ["", "n", "ng"]


static func make(rng: PyRandom, least: int = 2, most: int = 3) -> String:
	var own := rng.copy()
	# the older western names use up ``rng``; everything drawn after a name depends on that
	var n := rng.randint(least, most)
	for i in range(n):
		rng.below(ONSETS)
		rng.below(VOWELS)
		if i == n - 1 or rng.random() < 0.25:
			rng.below(CODAS)
	var word := ""
	for i in range(own.randint(least, mini(2, most))):
		var vowel: String = own.choice(EAST_VOWEL)
		word += own.choice(EAST_ONSET) + vowel + (own.choice(EAST_CODA) if vowel.length() == 1 else "")
	return word.left(1).to_upper() + word.substr(1)
