"""Languages per people: every name in the history has a native form and a meaning.

A language is a phonology (which sounds may start, carry and close a syllable)
plus a lexicon that is derived on demand: ``root("iron")`` is a pure function of
(world seed, language, concept). Names are compounds of roots, so the dwarven
and the elven word for "Ironhold" share a meaning but not a sound, and two
places of one people that share a concept share a syllable.

Nothing here touches the world; the history stage and the legends reader use it.
"""
from __future__ import annotations

import random
from dataclasses import dataclass

from .core import py_rng


@dataclass(frozen=True)
class Phonology:
    onsets: tuple[str, ...]
    vowels: tuple[str, ...]
    codas: tuple[str, ...]
    coda_chance: float = 0.5
    joiner: str = ""           # written between the roots of a compound
    open: bool = False         # nothing follows a vowel of two or more letters: "ling" and "lao", never "laong"


def _p(onsets: str, vowels: str, codas: str, coda_chance: float = 0.5, joiner: str = "", open: bool = False) -> Phonology:
    return Phonology(tuple(onsets.split()), tuple(vowels.split()), tuple(codas.split()), coda_chance, joiner, open)


# One sound system per people (keys are race keys from data/races.py).
PHONOLOGIES: dict[str, Phonology] = {
    "dwarf": _p("k d g z th r b m n kh dr gr st v l t sh", "a u o i e", "r l n k m th d z g rn", 0.6),
    "elf": _p("l th s v n f m r c el y h t d", "a e i ae ia ie o ea y", "l n r s th nd", 0.35),
    "human": _p("b br d f g h k l m n p r s st t v w tr gr", "a e i o u ea ai", "n r l s d m rd nd ck th", 0.5),
    "goblin": _p("g z k sn gr sk r b d x m sl", "a o u e i", "k g z b sh rg x t m", 0.7),
    "kobold": _p("sh k ch j f l n y b s", "i a ee u ay o", "s k l r b", 0.3),
    "gnome": _p("p t n w f gl b m tw d z kn", "i o e a u oo", "ck n m p s ng t", 0.5),
    "hobbit": _p("b p d m s t w f h l r fr dr", "o a i e u oo", "n m b ck ll d w s", 0.45),
    "faerie": _p("l s f n y v th w t", "i ii e a ia ae y ei", "l n s th", 0.25),
    "lizardman": _p("ss s z x t k ch h sl sk", "a i u e", "ss x k th z sh", 0.6),
    "dracon": _p("dr v k r z gh th s d kr", "a o ae u e y", "x r th k n s rn", 0.55),
    "felpurr": _p("m r p f s sh mr pr n l", "ee i a ao u ia", "r w rr sh l n", 0.4),
    "rawulf": _p("r w h g b v gr hr", "u a o ou e", "f lf r g rn k w", 0.55),
    "mook": _p("m h b g w th n", "oo o u a aa", "k m n g b", 0.5),
    "trang": _p("t' k' x' z r s t k ch q", "a i e u ee", "x k ng rr z t", 0.6, "'"),
    "umpani": _p("m b g p d mb ng k r w", "u a o i", "m n ng b p r", 0.55),
    "rattkin": _p("sk r t k sn n ch skr sq v", "i e a ee u", "k t ch x ss n rk", 0.6),
    "munk": _p("t s l p d n j th ch y", "e a o i u", "n ng m l p", 0.5),
    "gorn": _p("g th b r h w d m gr br", "o a u e", "rn r d n g m th ld", 0.65),
    "dane": _p("d v s m l kh z n ph x", "a ae e i o y", "s n th x l r", 0.45),
    "helazoid": _p("h l z j s n k hy v", "a e i ia oi ae", "l z d n s x", 0.35),
    "trynnie": _p("tr ch p t w n y k pw", "i ee y a u", "p k n t ck", 0.35),
    "rapax": _p("r x g k z v t kr sk d", "a u e o", "x k z g th rr", 0.7),
    "ancient": _p("ph th z x l n s v q", "ae o y a e io u", "th s n x l on", 0.4, "-"),
}
# The sounds of the eastern world. Worlds made before it (``WorldConfig.eastern`` False) keep those above, since the
# names of their places are written down in saved games. Dwarves, elves, goblins and kobolds speak as they always did.
EASTERN: dict[str, Phonology] = {
    "human": _p("zh ch sh l w y m h j q x b d t g f s", "a a ai ao e e i i o u u ia ei", "n ng", 0.5, open=True),
    "gnome": _p("g n d r m b s j ch k t p h", "a eo o u eu i ae", "n m ng k l", 0.4, open=True),
    "hobbit": _p("p b k t m n s h y", "a i u o", "n", 0.2, open=True),
    "faerie": _p("l h m y s x r", "a i i u ia ue ei", "n", 0.3, open=True),
    "lizardman": _p("k g s t m n z", "a i u e o", "n", 0.15, open=True),
    "dracon": _p("l j zh q r x ch g", "o a a ao i i e u u", "ng n", 0.35, open=True),
    "felpurr": _p("n m r t k h", "e a i o u", "n", 0.1, open=True),
    "rawulf": _p("m k h y w r t", "a o i u", "n", 0.15, open=True),
    "mook": _p("b p m z d t w", "ai e a a o o ei", "n ng", 0.2, open=True),
    "trang": _p("ts ch g k m s r", "u u i o a a", "n", 0.15, open=True),
    "umpani": _p("n m d g w h t", "iu o u a a ao", "ng n", 0.45, open=True),
    "rattkin": _p("n z ch sh j k", "e u i o", "n", 0.1, open=True),
    "munk": _p("t k s y h r g", "e u u a a o i", "n", 0.3, open=True),
    "gorn": _p("v r k d y sh m j dh bh", "a aa i u e", "n r sh m", 0.35, open=True),
    "dane": _p("h l y q x sh s", "u i i ui a a ia", "n", 0.3, open=True),
    "helazoid": _p("y f h l q w", "u a a i ei ing iao", "n", 0.2, open=True),
    "trynnie": _p("k d m h n t", "o a e i", "n", 0.1, open=True),
    "rapax": _p("g d r b z k sh", "o a a u u e i", "n", 0.3, open=True),
}
_DEFAULT = _p("b d f g k l m n r s t v", "a e i o u", "n r l s th", 0.4)

# --- concepts the lexicon knows -------------------------------------------------
NATURE = ("stone", "iron", "gold", "silver", "copper", "river", "mountain", "forest", "star", "fire", "ice",
          "storm", "sea", "sun", "moon", "shadow", "ash", "salt", "bone", "blood", "thorn", "root", "leaf",
          "mist", "sand", "glass", "crystal", "rain", "wind", "ember", "marsh", "snow", "dawn", "dusk", "aether")
QUALITY = ("old", "deep", "high", "bright", "dark", "red", "white", "black", "green", "swift", "strong",
           "silent", "holy", "lost", "broken", "last", "first", "hidden", "bitter", "golden", "pale", "wild", "true")
PLACE = ("hold", "hall", "gate", "ford", "haven", "watch", "crown", "hearth", "market", "well", "bridge",
         "tower", "field", "grove", "den", "nest", "spire", "vault", "home", "rest", "reach", "wall")
PERSON = ("hammer", "blade", "shield", "wolf", "hawk", "serpent", "seer", "singer", "walker", "warden", "keeper",
          "hand", "eye", "heart", "oath", "bearer", "born", "friend", "bane", "child", "speaker", "smith", "rider")
OBJECT = {
    "weapon": ("blade", "hammer", "spear", "fang", "bane", "edge"),
    "armor": ("shield", "helm", "ward", "scale", "wall"),
    "regalia": ("crown", "sceptre", "seal", "throne", "ring"),
    "instrument": ("horn", "drum", "harp", "bell", "voice"),
    "jewel": ("eye", "tear", "heart", "star", "ember"),
    "statue": ("watcher", "idol", "guardian", "face"),
    "device": ("engine", "lens", "compass", "key", "mirror", "loom"),
    "relic": ("hand", "skull", "robe", "staff", "word"),
}
# concepts that fit a landscape, used for place names
LANDSCAPE = {
    "mountain": ("stone", "iron", "high", "deep", "snow", "mountain", "silver"),
    "hills": ("stone", "copper", "green", "wind", "old", "gold"),
    "forest": ("leaf", "root", "green", "forest", "shadow", "thorn"),
    "grassland": ("wind", "golden", "sun", "river", "swift", "dawn"),
    "wetland": ("marsh", "mist", "dark", "rain", "bitter", "root"),
    "desert": ("sand", "sun", "salt", "red", "glass", "bone"),
    "tundra": ("ice", "snow", "white", "pale", "wind", "last"),
}
# deity spheres -> words for epithets and names
SPHERES = {
    "earth": ("stone", "mountain", "deep", "root"), "forge": ("fire", "iron", "hammer", "ember"),
    "war": ("blade", "blood", "shield", "red"), "death": ("bone", "ash", "silent", "last"),
    "nature": ("leaf", "forest", "green", "root"), "sky": ("storm", "wind", "hawk", "high"),
    "sun": ("sun", "dawn", "bright", "golden"), "moon": ("moon", "silver", "pale", "dusk"),
    "stars": ("star", "aether", "high", "first"), "sea": ("sea", "salt", "deep", "rain"),
    "knowledge": ("eye", "seer", "hidden", "true"), "trade": ("gold", "market", "bridge", "walker"),
    "harvest": ("field", "golden", "rain", "hearth"), "night": ("shadow", "dark", "dusk", "black"),
    "trickery": ("mist", "hidden", "serpent", "swift"), "law": ("oath", "seal", "true", "warden"),
    "healing": ("well", "hand", "bright", "heart"), "machines": ("engine", "crystal", "glass", "key"),
    "hunt": ("wolf", "fang", "wild", "swift"), "dreams": ("mist", "moon", "singer", "lost"),
}
_EPITHET = ("Father", "Mother", "Keeper", "Warden", "Lord", "Lady", "Watcher", "Maker", "Voice", "Shepherd")


def gloss(*concepts: str) -> str:
    """English reading of a compound: ("iron", "hold") -> "Ironhold"."""
    return "".join(concepts).capitalize()


class Language:
    def __init__(self, seed: int, key: str, name: str | None = None, eastern: bool = True):
        self.seed, self.key = seed, key
        self.phon = eastern and EASTERN.get(key) or PHONOLOGIES.get(key, _DEFAULT)
        self._roots: dict[str, str] = {}
        self._taken: set[str] = set()
        self.name = name or self.word(py_rng(seed, "lang-name", key)).capitalize()

    # ------------------------------------------------------------ sounds ----
    def _syllable(self, rng: random.Random, last: bool) -> str:
        """One syllable. It takes from ``rng`` what the old sounds of the people would, whichever are spoken: the history of
        a world draws from the same stream, and so it is the same history under either kind of names."""
        old = PHONOLOGIES.get(self.key, _DEFAULT)
        if self.phon is old:
            return self._sound(old, rng, last)
        own = random.Random()
        own.setstate(rng.getstate())
        self._sound(old, rng, last)
        return self._sound(self.phon, own, last)

    @staticmethod
    def _sound(p: Phonology, rng: random.Random, last: bool) -> str:
        coda = rng.choice(p.codas) if rng.random() < (p.coda_chance if last else 0.15) else ""
        onset, vowel = rng.choice(p.onsets), rng.choice(p.vowels)
        return onset + vowel + ("" if p.open and len(vowel) > 1 else coda)

    def word(self, rng: random.Random, syllables: int | None = None) -> str:
        """A pronounceable word without a meaning (proper names of gods, plagues, tongues)."""
        n = syllables or rng.choice((2, 2, 3))
        return "".join(self._syllable(rng, i == n - 1) for i in range(n))

    def root(self, concept: str) -> str:
        """The word of this language for a concept. Stable for a given world seed."""
        if concept not in self._roots:
            for salt in range(50):
                rng = py_rng(self.seed, "lang", self.key, concept, salt)
                w = self.word(rng, rng.choice((1, 1, 2)))
                if w not in self._taken:
                    break
            self._taken.add(w)
            self._roots[concept] = w
        return self._roots[concept]

    # ------------------------------------------------------------- names ----
    @staticmethod
    def _cap(word: str, joiner: str) -> str:
        if joiner == "-":
            return "-".join(part.capitalize() for part in word.split("-"))
        return word[0].upper() + word[1:]

    def compound(self, *concepts: str) -> tuple[str, str]:
        """(native word, meaning) for a chain of concepts."""
        parts = [self.root(c) for c in concepts]
        word = parts[0]
        for part in parts[1:]:
            if not self.phon.joiner and word[-1] == part[0]:
                part = part[1:] or part
            word += self.phon.joiner + part
        return self._cap(word, self.phon.joiner), gloss(*concepts)

    def person(self, rng: random.Random) -> tuple[str, str]:
        if rng.random() < 0.65:
            return self.compound(rng.choice(QUALITY + NATURE), rng.choice(PERSON))
        c = rng.choice(NATURE + PERSON)
        word = self.root(c) + self._syllable(rng, True)
        return self._cap(word, ""), gloss(c)

    def clan(self, rng: random.Random) -> tuple[str, str]:
        return self.compound(rng.choice(NATURE), rng.choice(PERSON))

    def place(self, rng: random.Random, landscape: str = "", kind: str = "") -> tuple[str, str]:
        first = rng.choice(LANDSCAPE.get(landscape, ()) + QUALITY[:8]) if landscape else rng.choice(QUALITY + NATURE)
        pool = {"fortress": ("hold", "gate", "watch", "wall", "tower"), "temple": ("hall", "well", "rest", "spire"),
                "precursor_vault": ("vault", "spire", "gate", "well"),
                "farm": ("field", "stead", "garden", "meadow", "croft"),
                "mine": ("pit", "delve", "shaft", "lode", "deep")}.get(kind, PLACE)
        return self.compound(first, rng.choice(pool))

    def deity(self, rng: random.Random, spheres: list[str]) -> tuple[str, str]:
        name = self._cap(self.word(rng), "")
        words = SPHERES.get(spheres[0], ("old",))
        return name, f"the {rng.choice(words).capitalize()} {rng.choice(_EPITHET)}"

    def thing(self, rng: random.Random, kind: str, hints: tuple[str, ...] = ()) -> tuple[str, str]:
        first = rng.choice(hints) if hints and rng.random() < 0.7 else rng.choice(QUALITY + NATURE)
        return self.compound(first, rng.choice(OBJECT.get(kind, PERSON)))
