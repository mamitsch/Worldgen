"""Character creation in the order of Wizardry: race, bonus points, profession, attributes.

Only the choices live here; ``worldgen.rpg`` says what is allowed and builds the character.
"""
from __future__ import annotations

import random

from worldgen import rpg
from worldgen.names import make_name
from worldgen.words import a

from .party import ATTRIBUTE_NAMES

PARTY_SIZE = 6
ALLOCATABLE = tuple(a for a in rpg.ATTRIBUTES if a != "kar")        # karma is rolled, never bought
CAP = rpg.DEFAULT_RULES.attribute_cap


def _words(s: str) -> str:
    return s[:1].upper() + s[1:] + "."


class Creation:
    def __init__(self, seed: int = 0):
        self.rng = random.Random(seed)
        self.members: list[rpg.Character] = []
        self.message = "Choose a people, roll the bonus points, then a profession."
        self.new_character()

    def new_character(self) -> None:
        self.name = make_name(self.rng)
        self.race = rpg.PLAYABLE[0]
        self.blood = self.element = None                # bloodline of a Yao, strong root of an ancestry
        self.technique = rpg.TECHNIQUES[0].key          # of humans and halves
        self.sex = "female"
        self.cls = "fighter"
        self.bonus = rpg.roll_bonus_points(self.rng)
        self.extra: dict[str, int] = {}                 # points put on top of what race and profession fix
        self._fit_class()

    # ------------------------------------------------------------ choices ----
    @property
    def full(self) -> bool:
        return len(self.members) >= PARTY_SIZE

    def eligible(self) -> list[str]:
        return rpg.eligible_classes(self.race, self.bonus, self.sex, blood=self.blood)

    def needed(self, cls: str) -> int:
        return rpg.points_needed(self.race, cls, self.sex, blood=self.blood)

    def _fit_class(self) -> None:
        ok = self.eligible()
        if self.cls not in ok and ok:
            self.cls = ok[0]
        self.extra = {}

    def set_race(self, race: str) -> None:
        self.race = race
        self.blood = (self.blood or rpg.BLOODLINES[0].key) if rpg.PEOPLE[race].blood == "any" else None
        self.element = self.roots[0] if len(self.roots) > 1 else None
        self._fit_class()

    @property
    def roots(self) -> tuple[str, ...]:
        """The elements to choose the strong root from; one or none leave no choice."""
        people = rpg.PEOPLE[self.race]
        return rpg.BLOOD_BY_KEY[self.blood or people.blood].elements if people.blood else ()

    @property
    def trains(self) -> bool:
        """Does this people choose a body technique?"""
        people = rpg.PEOPLE[self.race]
        return people.half or not people.blood

    def explain(self) -> list[tuple[str, str]]:
        """Words on what is chosen: roots, resistances and the gift, now and later."""
        people, out = rpg.PEOPLE[self.race], []
        name = lambda e: rpg.ELEMENT_BY_KEY[e].name                 # noqa: E731
        if people.blood:
            b = rpg.BLOOD_BY_KEY[self.blood or people.blood]
            changes = rpg.blood_attributes(self.race, self.blood) or people.attributes
            out.append((b.name,
                        ", ".join(f"{ATTRIBUTE_NAMES[a]} {v:+d}" for a, v in changes.items()) + ". Strong root "
                        + name(self.element or b.elements[0]) + "; " + " and ".join(name(e) for e in b.opposed)
                        + (" half as easy to learn." if people.half else " closed.")
                        + {"day": "", "night": " Sees by moonlight.", "dark": " Sees in total darkness."}[b.sight]))
            stages = [(20, 1), (40, 2)] if people.half else [(1, 1), (20, 2), (40, 3)]
            if people.half:
                out.append(("From birth", _words(rpg.stage_words(b, 0))))
            for lv, st in stages:                           # the resistances of an element are only named once, they grow evenly
                said = rpg.stage_words(b, st).split("; ")
                out.append((f"Level {lv}", _words("; ".join(w for w in said if lv == stages[0][0] or " resistance " not in w))))
        if self.trains:
            t = rpg.TECHNIQUE_BY_KEY[self.technique]
            out.append((t.name, _words(t.texts[0]) + ("" if people.blood else " Deepen it or begin another at levels 20 and 40.")))
        return out

    def set_blood(self, blood: str) -> None:
        self.blood = blood
        self._fit_class()

    def set_element(self, element: str) -> None:
        self.element = element

    def set_technique(self, technique: str) -> None:
        self.technique = technique

    def set_sex(self, sex: str) -> None:
        self.sex = sex
        self._fit_class()

    def set_class(self, cls: str) -> bool:
        if cls not in self.eligible():
            c = rpg.CLASS_BY_KEY[cls]
            why = f"only {c.sex} characters" if c.sex and c.sex != self.sex else f"{self.needed(cls)} bonus points"
            self.message = f"{a(c.name).capitalize()} takes {why}."
            return False
        self.cls = cls
        self.extra = {}
        return True

    def reroll(self) -> None:
        self.bonus = rpg.roll_bonus_points(self.rng)
        self._fit_class()
        self.message = f"Rolled {self.bonus} bonus points."

    def rename(self) -> None:
        self.name = make_name(self.rng)

    # --------------------------------------------------------- attributes ----
    def base(self, attr: str) -> int:
        return rpg.starting_attributes(self.race, self.sex, blood=self.blood).get(attr, 0)

    def minimum(self, attr: str) -> int:
        """What race and profession fix: the race's value, raised to the profession's requirement."""
        return max(self.base(attr), rpg.CLASS_BY_KEY[self.cls].requirements.get(attr, 0))

    def value(self, attr: str) -> int:
        return self.minimum(attr) + self.extra.get(attr, 0)

    @property
    def remaining(self) -> int:
        return self.bonus - sum(self.value(a) - self.base(a) for a in ALLOCATABLE)

    def add(self, attr: str, step: int) -> None:
        new = self.extra.get(attr, 0) + step
        if new < 0 or (step > 0 and (self.remaining <= 0 or self.value(attr) >= CAP)):
            return
        self.extra[attr] = new

    # ------------------------------------------------------------- finish ----
    def create(self) -> "rpg.Character | None":
        if self.full:
            self.message = "The party is full."
            return None
        name = self.name.strip()
        if not name or any(m.name == name for m in self.members):
            self.message = "Give the character a name nobody else in the party has."
            return None
        allocate = {a: self.value(a) - self.base(a) for a in ALLOCATABLE if self.value(a) > self.base(a)}
        try:
            ch = rpg.create_character(name, self.race, self.cls, sex=self.sex, bonus=self.bonus, allocate=allocate,
                                      seed=self.rng.randrange(1 << 30), blood=self.blood, element=self.element,
                                      technique=self.technique if self.trains else None)
        except ValueError as err:
            self.message = str(err).capitalize() + "."
            return None
        self.members.append(ch)
        self.message = f"{ch.name} joins the party."
        self.new_character()
        return ch

    def dismiss(self, index: int) -> None:
        """Send a member away again: a party may be as small as one."""
        if 0 <= index < len(self.members):
            self.message = f"{self.members.pop(index).name} leaves the party."

    @property
    def advice(self) -> str:
        """What the size of the party means."""
        n = len(self.members)
        if n == 0:
            return "One to six may set out. Experience is shared, so a small party rises faster."
        if n == PARTY_SIZE:
            return "A full party is the safest. Experience is shared by six."
        pace = f"{PARTY_SIZE / n:.1f}".removesuffix(".0")
        return f"Experience is shared: from the same fight each of {n} gets {pace} times what each of six would." if n > 1 else \
            "Alone you get all the experience, but a pack in the open is usually deadly. Two are far safer."

    def fill(self) -> None:
        """Complete the party with ready-made companions."""
        from .party import DEFAULT_PARTY
        for name, race, cls in DEFAULT_PARTY:
            if self.full:
                break
            if not any(m.name == name or m.cls_key == cls for m in self.members):
                self.members.append(rpg.create_character(name, race, cls, seed=self.rng.randrange(1 << 30)))
        self.message = "Companions join. The party is ready."
