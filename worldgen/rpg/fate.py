"""A character rolled by fate: people, blood, root, body training, seven values and perhaps a gift. All of it is fixed.

The player only picks the profession and decides which attribute each of the seven values belongs to:

    fate = roll_fate(rng)
    fate.values                                 # (13, 8, 11, 6, 12, 9, 14), in the order of ``ORDER``
    fate.classes()                              # professions that some arrangement allows
    order = fate.arrange("samurai")             # a good one: {"str": 14, "spd": 13, ...}
    ch, beast = fate.create("Ling", "samurai", order, seed=1)

About every other roll brings a **gift**: a treasure that grows with its bearer (``treasures``), a wakeful blood, or a
spirit beast, which takes a place in the party.
"""
from __future__ import annotations

import random
from dataclasses import dataclass
from functools import lru_cache

from .character import Character, create_character, starting_attributes
from .classes import CLASSES, character_class
from .dao import ELEMENTS, PATH_BY_KEY
from .items import ITEM_BY_KEY
from .lineage import ANCESTORS_MARK, BLOOD_BY_KEY, BLOODLINES, PEOPLE, TECHNIQUES, blood_attributes
from .rules import ATTRIBUTES, DEFAULT_RULES, clamp
from .treasures import WEAPONS

try:
    from . import beasts as _beasts
except ImportError:                             # until the spirit beasts are in, no roll brings one
    _beasts = None

ORDER = ATTRIBUTES[:-1]                         # karma is rolled as well, but stays karma
CAP = DEFAULT_RULES.attribute_cap
DICE, SIDES, PLUS = 2, 6, 3                     # one value: 5 to 15
LEAST, MOST = 62, 84                            # sum of the seven; anything else is rolled again

PEOPLE_WEIGHT = {"human": 36, "dwarf": 12, "elf": 12, "yao": 16, "half_dwarf": 8, "half_elf": 8, "half_yao": 8}
RARE_BLOODS = ("dragon", "phoenix", "qilin")    # a third as often as the others
# percent of the rolls; what is missing to a hundred brings nothing
GIFTS = {"weapon": 16, "pearl": 10, "ring": 10, "beast": 10, "blood": 5}
HUMAN_BLOOD = 1                                 # ... "blood" for a human: heart blood is the rarest of all gifts
GIFT_WORDS = {"weapon": "Weapon of fate", "pearl": "Treasure of the Dao", "ring": "Spatial treasure", "beast": "Spirit beast",
              "blood": "Gift of the blood"}


@dataclass(frozen=True)
class Gift:
    kind: str                   # a key of ``GIFTS``
    key: str                    # of the item or the beast; "" for a gift that is in the blood itself
    name: str
    text: str


@dataclass(frozen=True)
class Fate:
    people: str
    blood: str | None           # of a Yao or half-Yao: the bloodline; None: what the people brings
    element: str | None         # the strong root; None for humans
    technique: str | None       # body training of humans and halves
    values: tuple[int, ...]     # in the order of ``ORDER``, until somebody arranges them
    karma: int
    gift: Gift | None = None

    @property
    def total(self) -> int:
        return sum(self.values)

    @property
    def luck(self) -> int:
        """Percent of all rolls whose values add up to less."""
        return round(100 * sum(p for s, p in _sums().items() if s < self.total))

    # ------------------------------------------------------------ values ----
    def change(self, attr: str) -> int:
        """What people and blood add to or take from an attribute."""
        return starting_attributes(self.people, blood=self.blood)[attr] - starting_attributes("human")[attr] \
            + (1 if self.gift and self.gift.kind == "blood" and attr in self._marked else 0)

    @property
    def wakeful(self) -> bool:
        """Of a half whose blood does not sleep until level 20."""
        return PEOPLE[self.people].half and self.gift is not None and self.gift.kind == "blood"

    @property
    def _marked(self) -> tuple[str, ...]:
        """Attributes that the ancestor's mark raises: those the blood is strong in."""
        p = PEOPLE[self.people]
        if p.half or not p.blood:
            return ()
        return tuple(a for a, v in (blood_attributes(self.people, self.blood) or p.attributes).items() if v > 0)

    def attributes(self, order: dict[str, int]) -> dict[str, int]:
        """The attributes that come of an arrangement."""
        return {a: int(clamp(order[a] + self.change(a), 1, CAP)) for a in ORDER}

    def _needs(self, cls: str) -> dict[str, int]:
        """The least value for each attribute that lets the profession in."""
        req = character_class(cls).requirements
        return {a: req[a] - self.change(a) if req.get(a, 0) > 1 else 0 for a in ORDER}

    def allows(self, cls: str) -> bool:
        return _fits(list(self._needs(cls).values()), self.values)

    def classes(self) -> list[str]:
        return [c.key for c in CLASSES if self.allows(c.key)]

    def missing(self, cls: str, order: dict[str, int]) -> dict[str, int]:
        """Attributes that an arrangement leaves too low for a profession: attribute -> what it needs."""
        now = self.attributes(order)
        return {a: v for a, v in character_class(cls).requirements.items() if a in now and now[a] < v}

    def arrange(self, cls: str) -> dict[str, int]:
        """The best values on what the profession lives by, as far as its other demands allow. If no arrangement
        opens the profession, simply the best on top."""
        c, needs, left, out = character_class(cls), self._needs(cls), sorted(self.values, reverse=True), {}
        possible = self.allows(cls)
        first = [a for a in c.primary if a in ORDER]
        for a in first + [a for a in ("vit", "spd", "dex", "str", "int", "pie", "per") if a not in first]:
            others = [needs[b] for b in ORDER if b not in out and b != a]
            for i, v in enumerate(left):
                rest = left[:i] + left[i + 1:]
                useful = v + self.change(a) <= CAP or i == len(left) - 1
                if useful and (not possible or v >= needs[a] and _fits(others, rest)):
                    break
            else:                                   # more than the attribute can hold is still better than a closed door
                i = next(i for i, v in enumerate(left) if v >= needs[a] and _fits(others, left[:i] + left[i + 1:]))
            out[a] = left.pop(i)
        return {a: out[a] for a in ORDER}

    def advice(self) -> str:
        """The profession that suits the roll best: strong in what it lives by, and with a use for the gift."""
        def worth(key: str) -> float:
            c, now = character_class(key), self.attributes(self.arrange(key))
            first = [a for a in c.primary if a in ORDER]
            usable = self.gift is not None and self.gift.kind == "weapon" and ITEM_BY_KEY[self.gift.key].usable_by(c)
            learns = usable and ITEM_BY_KEY[self.gift.key].skill in c.primary
            return sum(now[a] for a in first) / len(first) + sum(c.requirements.values()) / 25 + 2 * usable + 2 * learns
        return max(self.classes(), key=worth)

    # ------------------------------------------------------------ create ----
    def create(self, name: str, cls: str, order: dict[str, int] | None = None, sex: str = "female",
               seed: int = 0) -> tuple[Character, "Character | None"]:
        """The level 1 character, and the spirit beast that comes along if the gift is one."""
        order = order or self.arrange(cls)
        if sorted(order) != sorted(ORDER) or sorted(order.values()) != sorted(self.values):
            raise ValueError("the rolled values are fixed, only their places are free")
        ch = create_character(name, self.people, cls, sex=sex, seed=seed, blood=self.blood, element=self.element,
                              technique=self.technique, attributes=dict(self.attributes(order), kar=self.karma))
        return ch, self._bestow(ch, seed)

    def _bestow(self, ch: Character, seed: int):
        g = self.gift
        if g is None:
            return None
        if g.kind == "beast":
            return _beasts.spirit_beast(g.key, owner=ch, seed=seed)
        if g.key:
            it = ch.give(g.key)
            if it.ammo and not ch.count("arrow"):
                ch.give("arrow", 60)
            if it.kind == "accessory" or it.kind == "weapon" and ch.can_use(it) and "unarmed" not in ch.abilities:
                ch.equip(it)
        elif self.wakeful:
            ch.wake_blood()
        else:
            ch.insights.add(ANCESTORS_MARK)
        return None


def _fits(needs, values) -> bool:
    return all(v >= n for v, n in zip(sorted(values, reverse=True), sorted(needs, reverse=True)))


@lru_cache(maxsize=1)
def _sums() -> dict[int, float]:
    """How likely each sum of the seven values is."""
    out = {PLUS * len(ORDER): 1.0}
    for _ in range(DICE * len(ORDER)):
        new: dict[int, float] = {}
        for s, p in out.items():
            for side in range(1, SIDES + 1):
                new[s + side] = new.get(s + side, 0) + p / SIDES
        out = new
    out = {s: p for s, p in out.items() if LEAST <= s <= MOST}
    whole = sum(out.values())
    return {s: p / whole for s, p in out.items()}


# ---------------------------------------------------------------- rolling
def roll_fate(rng: random.Random) -> Fate:
    people = rng.choices(list(PEOPLE_WEIGHT), list(PEOPLE_WEIGHT.values()))[0]
    p = PEOPLE[people]
    blood = rng.choices(BLOODLINES, [1 if b.key in RARE_BLOODS else 3 for b in BLOODLINES])[0].key if p.blood == "any" else None
    roots = BLOOD_BY_KEY[blood or p.blood].elements if p.blood else ()
    element = rng.choice(roots) if roots else None
    technique = rng.choice(TECHNIQUES).key if p.half or not p.blood else None
    karma, gift = rng.randint(3, 15), _roll_gift(rng, people, blood, element)
    while True:                                     # until the values are good for at least one profession
        values = tuple(PLUS + sum(rng.randint(1, SIDES) for _ in range(DICE)) for _ in ORDER)
        if LEAST <= sum(values) <= MOST and (fate := Fate(people, blood, element, technique, values, karma, gift)).classes():
            return fate


def _roll_gift(rng, people: str, blood: str | None, element: str | None) -> Gift | None:
    chance = dict(GIFTS)
    if people == "human":
        chance["blood"] = HUMAN_BLOOD
    if _beasts is None:
        del chance["beast"]
    kind = rng.choices([*chance, ""], [*chance.values(), 100 - sum(chance.values())])[0]
    if not kind:
        return None
    if kind == "blood":
        return _blood_gift(rng, people, blood)
    if kind == "beast":
        kinds = _beasts.SPIRIT_BEASTS
        weights = [b.weight * (4 if b.key == blood else 2 if element and b.element == element else 1) for b in kinds]
        b = rng.choices(kinds, weights)[0]
        return Gift(kind, b.key, b.name, f"{b.text}; takes a place in the party")
    if kind == "ring":
        key = "fate_ring_1"
    else:
        # mostly of the own root, never of an element the blood is closed to
        shut = BLOOD_BY_KEY[blood or PEOPLE[people].blood].opposed if PEOPLE[people].blood else ()
        e = rng.choices(ELEMENTS, [0 if e.key in shut else 6 if e.key == element else 1 for e in ELEMENTS])[0].key
        key = f"fate_pearl_{e}_1" if kind == "pearl" else f"fate_{rng.choice(list(WEAPONS))}_{e}_1"
    it = ITEM_BY_KEY[key]
    text = it.description
    if kind == "weapon":
        path = next((p.name for p in PATH_BY_KEY.values() if it.skill in p.skills), "")
        text = (f"for the {path} path; " if path else "") + f"damage {it.damage}; " + text
    return Gift(kind, key, it.name, text)


def _blood_gift(rng, people: str, blood: str | None) -> Gift:
    p = PEOPLE[people]
    if not p.blood:                                 # the rule stands: a human takes in blood late, and only by a treasure
        it = ITEM_BY_KEY["fate_blood_" + rng.choices(BLOODLINES, [1 if b.key in RARE_BLOODS else 3 for b in BLOODLINES])[0].key]
        return Gift("blood", it.key, it.name, it.description)
    name = BLOOD_BY_KEY[blood or p.blood].name
    if p.half:
        return Gift("blood", "", "Wakeful Blood", f"the {name} blood is awake from birth and can become pure at level 20, ancestral at 40")
    return Gift("blood", "", "Mark of the Ancestor", f"+1 to what the {name} blood is strong in; it becomes pure and ancestral "
                "without essence and without the trial")
