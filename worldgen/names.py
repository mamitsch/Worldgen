"""Tiny syllable-based name generator (placeholder for per-culture languages)."""
from __future__ import annotations

import random

_ONSET = ["", "b", "br", "d", "dr", "f", "g", "gr", "h", "k", "kh", "l", "m", "n", "r", "s", "sh", "t", "th", "v", "z", "y", "w"]
_VOWEL = ["a", "e", "i", "o", "u", "ae", "ia", "ou", "y"]
_CODA = ["", "", "n", "r", "l", "s", "th", "m", "k", "nd", "rn", "sh"]


def make_name(rng: random.Random, min_syl: int = 2, max_syl: int = 3) -> str:
    n = rng.randint(min_syl, max_syl)
    word = "".join(rng.choice(_ONSET) + rng.choice(_VOWEL) + (rng.choice(_CODA) if i == n - 1 or rng.random() < 0.25 else "")
                   for i in range(n))
    return word.capitalize()
