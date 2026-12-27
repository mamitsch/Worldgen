"""Character creation in the order of Wizardry: race, bonus points, profession, attributes.

Only the choices live here; ``worldgen.rpg`` says what is allowed and builds the character.
"""
from __future__ import annotations

import random

from worldgen import rpg
from worldgen.names import make_name
from worldgen.words import a

from .fateroll import FateRoll
from .party import ATTRIBUTE_NAMES

PARTY_SIZE = 6
ALLOCATABLE = tuple(a for a in rpg.ATTRIBUTES if a != "kar")        # karma is rolled, never bought
CAP = rpg.DEFAULT_RULES.attribute_cap


def _words(s: str) -> str:
    return s[:1].upper() + s[1:] + "."


class Creation:
    def __init__(self, seed: int = 0, fate_seed: int | None = None):
        """``fate_seed`` fixes what fate rolls; without it every visit brings other characters."""
        self.rng = random.Random(seed)
        self.fate: FateRoll | None = None               # while fate rolls the characters, see ``by_fate``
        self._fate_seed = fate_seed
        self._roll: FateRoll | None = None              # its rolls, kept while the player looks at the other screen
        self._chosen: dict = {}                         # what stood on the ordinary screen meanwhile
        self.with_beast: list[tuple] = []               # (hero, spirit beast) of those that belong together
        self.members: list[rpg.Character] = []
        self.message = "Choose a people, roll the bonus points, then a profession."
        self.new_character()

    def new_character(self) -> None:
        self.name, self.named = make_name(self.rng), False          # named: by the player, so rolling keeps it
        if self.fate is not None:
            self.fate.used()
            self._show_fate()
            return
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

    # -------------------------------------------------------------- fate ----
    def by_fate(self, on: bool) -> None:
        """Let fate roll the characters, or choose everything again. Neither loses what the other had."""
        if on == (self.fate is not None):
            return
        mine = ("race", "blood", "element", "technique", "cls", "extra", "bonus")
        if on:
            self._chosen = {k: getattr(self, k) for k in mine}
            self._roll = self._roll or FateRoll(self._fate_seed)
            self.fate = self._roll
            self._show_fate()
            self.message = "Fate decides who you are. You choose the profession and the place of each value."
        else:
            self.fate = None
            vars(self).update(self._chosen)
            self.message = "Choose a people, roll the bonus points, then a profession."

    def _show_fate(self) -> None:
        f = self.fate.fate
        self.race, self.blood, self.element, self.technique = f.people, f.blood, f.element, f.technique
        self.cls = self.fate.cls

    def leaf(self, step: int) -> None:
        if self.fate.leaf(step):
            self._show_fate()
            self.message = f"Roll {self.fate.at + 1} of {len(self.fate.rolls)}."
        else:
            self.message = "There is no earlier roll." if step < 0 else "That was the latest roll."

    def keep(self) -> None:
        self.message = self.fate.keep()

    def recall(self, i: int | None = None) -> None:
        """Show a roll that was kept: that one, or the next in turn."""
        if not self.fate.kept:
            self.message = "Nothing is kept yet."
            return
        self.fate.recall_next() if i is None else self.fate.recall(i)
        self._show_fate()
        self.message = "This one was kept."

    def swap(self, attr: str) -> None:
        self.fate.pick(attr)
        if self.fate.picked:
            self.message = f"{ATTRIBUTE_NAMES[attr]}: now click the attribute to swap it with."
        else:
            self.message = self.fate.obstacle or "Swapped."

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
            asleep = people.half and not (self.fate is not None and self.fate.fate.wakeful)
            stages = [(20, 1), (40, 2)] if asleep else [(1, 1), (20, 2), (40, 3)]
            if asleep:
                out.append(("At birth", _words(rpg.stage_words(b, 0))))
            for lv, st in stages:                           # the resistances of an element are only named once, they grow evenly
                said = rpg.stage_words(b, st).split("; ")
                out.append((f"Level {lv}", _words("; ".join(w for w in said if lv == stages[0][0] or " resistance " not in w))))
        if self.trains:
            t = rpg.TECHNIQUE_BY_KEY[self.technique]
            out.append(("Training" if self.fate is not None else t.name, _words(t.texts[0]) + ("" if people.blood else " Deepen it or begin another at levels 20 and 40.")))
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
        if self.fate is None:
            self._fit_class()

    def set_class(self, cls: str) -> bool:
        if self.fate is not None:
            self.message = self.fate.set_class(cls)
            self.cls = self.fate.cls
            return self.cls == cls
        if cls not in self.eligible():
            c = rpg.CLASS_BY_KEY[cls]
            why = f"only {c.sex} characters" if c.sex and c.sex != self.sex else f"{self.needed(cls)} bonus points"
            self.message = f"{a(c.name).capitalize()} takes {why}."
            return False
        self.cls = cls
        self.extra = {}
        return True

    def reroll(self) -> None:
        if self.fate is not None:
            self.fate.roll()
            if not self.named:
                self.rename()
            self._show_fate()
            gift = self.fate.fate.gift
            self.message = f"Roll {self.fate.count}: " + (f"{gift.name}!" if gift else "no gift this time.")
            return
        self.bonus = rpg.roll_bonus_points(self.rng)
        self._fit_class()
        self.message = f"Rolled {self.bonus} bonus points."

    def rename(self) -> None:
        self.name, self.named = make_name(self.rng), False

    def type_name(self, name: str) -> None:
        self.name, self.named = name, bool(name)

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
        if self.fate is not None:
            return self._create_fated(name)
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

    def _create_fated(self, name: str) -> "rpg.Character | None":
        why = self.fate.obstacle
        fate = self.fate.fate
        if why is None and fate.gift and fate.gift.kind == "beast" and len(self.members) + 2 > PARTY_SIZE:
            why = "A spirit beast takes a place of its own. Dismiss somebody first."
        if why:
            self.message = why
            return None
        ch, beast = fate.create(name, self.fate.cls, dict(self.fate.order), self.sex, seed=self.rng.randrange(1 << 30))
        self.members.append(ch)
        if beast is not None:
            self.members.append(beast)
            self.with_beast.append((ch, beast))
        self.new_character()
        self.message = f"{ch.name} joins the party" + (f", and {beast.name} with them." if beast is not None else ".")
        return ch

    def dismiss(self, index: int) -> None:
        """Send a member away again: a party may be as small as one. Hero and spirit beast go together."""
        if 0 <= index < len(self.members):
            who = self.members[index]
            both = next((p for p in self.with_beast if any(m is who for m in p)), (who,))
            self.with_beast = [p for p in self.with_beast if p is not both]
            self.members[:] = [m for m in self.members if not any(m is b for b in both)]
            self.message = " and ".join(m.name for m in both) + (" leaves" if len(both) == 1 else " leave") + " the party."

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
