"""Tiny syllable-based name generator for what no people has named: rivers, regions, volcanoes."""
from __future__ import annotations

import random

_ONSET = ["", "b", "br", "d", "dr", "f", "g", "gr", "h", "k", "kh", "l", "m", "n", "r", "s", "sh", "t", "th", "v", "z", "y", "w"]
_VOWEL = ["a", "e", "i", "o", "u", "ae", "ia", "ou", "y"]
_CODA = ["", "", "n", "r", "l", "s", "th", "m", "k", "nd", "rn", "sh"]


# the eastern world: one or two vowels, and only n and ng close a syllable
_EAST_ONSET = ["b", "ch", "d", "f", "g", "h", "j", "k", "l", "m", "n", "q", "r", "s", "sh", "t", "w", "x", "y", "zh"]
_EAST_VOWEL = ["a", "a", "e", "i", "i", "o", "u", "ai", "ao", "ei", "ia"]
_EAST_CODA = ["", "n", "ng"]


def make_name(rng: random.Random, min_syl: int = 2, max_syl: int = 3, eastern: bool = True) -> str:
    """``eastern`` changes the sounds only: ``rng`` is used up just the same, so nothing else in a world depends on it."""
    own = random.Random()
    own.setstate(rng.getstate())
    n = rng.randint(min_syl, max_syl)
    word = "".join(rng.choice(_ONSET) + rng.choice(_VOWEL) + (rng.choice(_CODA) if i == n - 1 or rng.random() < 0.25 else "")
                   for i in range(n))
    if eastern:
        word = ""
        for i in range(own.randint(min_syl, min(2, max_syl))):
            vowel = own.choice(_EAST_VOWEL)
            word += own.choice(_EAST_ONSET) + vowel + (own.choice(_EAST_CODA) if len(vowel) == 1 else "")
    return word.capitalize()
