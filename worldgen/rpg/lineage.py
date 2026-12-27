"""Where a character comes from: ancestry, bloodline and the training of the body.

* **Peoples.** Humans, dwarves, elves and Yao, and the halves of a human parent (``PEOPLE``).
* **Ancestry** is the blood of dwarves (stone) and elves (forest). It comes with the people.
* **Bloodline** is the blood of a Yao, a beast that took human shape. The player chooses one of twelve.
* **Body techniques** are what humans have instead: they choose how to temper their body.

All of them grow alike, at the levels of ``STEPS`` and for the same skill points. The *stage* of a blood is 0 while it
sleeps, then 1 awakened, 2 pure, 3 ancestral. What it gives is plain numbers, read by key through ``Character.body_mod``:

    physical        percent off every blow          poison      percent sooner that poison ends, 100: immune
    resist_<realm>  resistance to a realm           resist_all  ... to every realm
    hp, mana        percent on top                  initiative  acts earlier

and a *gift*, whose rules are in ``combat`` and ``magic``, found by ``Character.gift(key)``.

    ch = create_character("Ling", "yao:fox", "mage")         # people and blood in one word
    ch.blood, ch.blood_stage, ch.sight                       # "fox", 1, "night"
"""
from __future__ import annotations

from dataclasses import dataclass, field

DAY, NIGHT, DARK = "day", "night", "dark"       # sight: by daylight, by moonlight too, in total darkness too
# percent to hit that the dark costs without a light: by moonlight, in total darkness
BLINDNESS = {DAY: (0, 10, 25), NIGHT: (0, 0, 25), DARK: (0, 0, 0)}
ASLEEP, AWAKENED, PURE, ANCESTRAL = range(4)
STAGE_NAMES = ("asleep", "awakened", "pure", "ancestral")

STEPS = ((1, 0), (20, 20), (40, 30))            # level and skill points of each step of the body; the first is the birth
ESSENCE_GRADE, ESSENCE_PIECES = 2, 5            # what a full blood drinks to become pure: ``data.reagents``
ANCESTOR_TIER = 35                              # monster level of the last floor whose hall shows the ancestor
ANCESTOR = "ancestor"                           # the insight that hall gives
ANCESTORS_MARK = "ancestors_mark"               # a gift of fate that stands for essence and trial, see ``fate``
TREASURE_LEVEL = 40                             # from here on a human can take in the blood of a treasure

OPPOSED = {"lightning": "earth", "fire": "water", "wind": "metal", "shadow": "light"}
OPPOSED |= {b: a for a, b in OPPOSED.items()}
REALM_OF = {"lightning": "air", "wind": "air", "fire": "fire", "water": "water", "earth": "earth", "metal": "earth",
            "shadow": "mental", "light": "divine"}
_AGAINST = {"air": "earth", "earth": "air", "fire": "water", "water": "fire", "mental": "divine", "divine": "mental"}


@dataclass(frozen=True)
class People:
    key: str
    attributes: dict = field(default_factory=dict)      # against a human
    blood: str = ""             # the ancestry; "any": one of the bloodlines; "" for humans
    half: bool = False
    weight: int = 0             # how much the attributes of a bloodline count
    start: int = AWAKENED       # stage of the blood at level 1
    lesson: int = 0             # skill points a level brings on top


_P = People
PEOPLE: dict[str, People] = {p.key: p for p in (
    _P("human", lesson=1),
    _P("dwarf", {"str": 2, "vit": 2, "dex": -2, "spd": -2}, "stone"),
    _P("elf", {"int": 2, "pie": 2, "str": -2, "vit": -2}, "forest"),
    _P("yao", blood="any", weight=3),
    _P("half_dwarf", {"str": 1, "vit": 1, "dex": -1, "spd": -1}, "stone", True, start=ASLEEP, lesson=1),
    _P("half_elf", {"int": 1, "pie": 1, "str": -1, "vit": -1}, "forest", True, start=ASLEEP, lesson=1),
    _P("half_yao", blood="any", half=True, weight=1, start=ASLEEP, lesson=1),
)}


@dataclass(frozen=True)
class Blood:
    key: str
    name: str
    elements: tuple[str, ...]           # the strong root is one of them
    gift: str                           # key of the rule
    texts: tuple[str, str, str]         # what the gift does, awakened, pure and ancestral
    up: tuple[str, ...] = ()            # attributes of a bloodline
    down: tuple[str, ...] = ()
    sight: str = DAY
    mods: tuple[dict, dict, dict] = ({}, {}, {})        # by stage
    asleep: dict = field(default_factory=dict)          # what a half has from birth

    @property
    def opposed(self) -> tuple[str, ...]:
        return tuple(OPPOSED[e] for e in self.elements)

    @property
    def is_bloodline(self) -> bool:
        return bool(self.up)


def _line(key, name, element, up, down, gift, texts, sight=DAY, mods=({}, {}, {})) -> Blood:
    """A bloodline: resistance to the side of its element, weakness to the other."""
    realm = REALM_OF[element]
    own = [{**m, "resist_" + realm: 10 * (i + 1), "resist_" + _AGAINST[realm]: -10} for i, m in enumerate(mods)]
    return Blood(key, name, (element,), gift, texts, tuple(up.split()), tuple(down.split()), sight, tuple(own),
                 {"resist_" + realm: 5, "resist_" + _AGAINST[realm]: -5})


BLOODLINES: tuple[Blood, ...] = (
    _line("dragon", "Dragon", "lightning", "str vit", "dex pie", "breath",
          ("breathes lightning on a whole group", "breathes lightning that also slows", "the first breath of a fight calls the "
           "dragon shape: a quarter more damage, blows 15 % weaker")),
    _line("phoenix", "Phoenix", "fire", "pie per", "str dex", "rebirth",
          ("once a fight survives a deadly blow with a tenth of the hit points", "once a fight survives a deadly blow with a third of the hit points",
           "once a fight survives a deadly blow with two thirds of the hit points")),
    _line("tiger", "Tiger", "metal", "str spd", "int per", "claws",
          ("claws, and one blow in a hundred kills", "sharper claws, one blow in fifty kills", "claws like blades, three blows in a hundred kill"), NIGHT),
    _line("tortoise", "Tortoise", "water", "vit pie", "spd dex", "shell",
          ("every blow is 15 % weaker", "every blow is 22 % weaker", "every blow is 30 % weaker"), DARK,
          ({"physical": 15}, {"physical": 22}, {"physical": 30})),
    _line("qilin", "Qilin", "earth", "vit per", "str spd", "grace",
          ("heals 15 % better, and the worst wounded companion recovers a little every round", "heals 25 % better, and the worst wounded companion "
           "recovers every round", "heals 40 % better, and the worst wounded companion recovers fast")),
    _line("peng", "Peng", "wind", "spd dex", "vit pie", "wings",
          ("flies: harder to hit, but no mail or plate", "flies faster: much harder to hit", "flies like the storm: hardly to be hit"),
          mods=({}, {"ac": 2}, {"ac": 4})),
    _line("fox", "Fox", "shadow", "int per", "str vit", "mirage",
          ("one blow in ten strikes an image", "three blows in twenty strike an image", "one blow in five strikes an image"), NIGHT),
    _line("crow", "Golden Crow", "light", "int pie", "vit per", "sunlight",
          ("its light may blind a foe each round and burns the undead", "its light often blinds a foe and burns the undead",
           "its light blinds a foe every other round and sears the undead")),
    _line("wolf", "Wolf", "wind", "dex vit", "int pie", "pack",
          ("hits 5 % more often and a tenth harder where a companion has struck", "hits 8 % more often and a quarter harder where a companion "
           "has struck", "hits 12 % more often and two fifths harder where a companion has struck"), NIGHT),
    _line("serpent", "Serpent", "water", "int dex", "per spd", "fangs",
          ("three hits in ten poison", "four hits in ten poison", "every other hit poisons"), DARK,
          ({"poison": 100}, {"poison": 100}, {"poison": 100})),
    _line("ape", "Ape", "earth", "str dex", "pie per", "fury",
          ("one attack in ten is followed by another", "one attack in five is followed by another", "three attacks in ten are followed by another")),
    _line("crane", "Crane", "light", "spd pie", "str vit", "breathing",
          ("mana returns in a fight and spells strike a tenth harder", "mana returns faster and spells strike a fifth harder",
           "mana returns fast and spells strike a third harder")),
)
ANCESTRIES: tuple[Blood, ...] = (
    Blood("stone", "Stone", ("metal", "earth"), "stone",
          ("badly hurt, once a fight: two rounds of stone, half harm", "stone for three rounds",
           "stone for four rounds"),
          sight=DARK, mods=({"physical": 10, "poison": 50}, {"physical": 14, "poison": 75}, {"physical": 18, "poison": 100}),
          asleep={"physical": 5, "poison": 25}),
    Blood("forest", "Forest", ("wind", "water"), "sap",
          ("wounds close a little every round", "wounds close every round", "wounds close fast"),
          sight=NIGHT, mods=({"resist_all": 15}, {"resist_all": 20}, {"resist_all": 25}), asleep={"resist_all": 8}),
)
BLOOD_BY_KEY = {b.key: b for b in BLOODLINES + ANCESTRIES}


@dataclass(frozen=True)
class Technique:
    key: str
    name: str
    mods: tuple[dict, dict, dict]       # by depth
    texts: tuple[str, str, str]


def _t(key, name, text, *steps) -> Technique:
    return Technique(key, name, tuple(m for m, _ in steps), tuple(text.format(w) for _, w in steps))


TECHNIQUES: tuple[Technique, ...] = (
    _t("iron_skin", "Iron Skin", "every blow {} weaker", *(({"physical": n}, f"{n} %") for n in (5, 10, 15))),
    _t("jade_bones", "Jade Bones", "hit points +{}", *(({"hp": n}, f"{n} %") for n in (5, 10, 15))),
    _t("clean_marrow", "Clean Marrow", "poison ends {} sooner", ({"poison": 25}, "25 %"), ({"poison": 50}, "50 %"),
       ({"poison": 75, "health": 1}, "75 %")),
    _t("open_meridians", "Open Meridians", "mana +{}", *(({"mana": n}, f"{n} %") for n in (10, 20, 30))),
    _t("thunder_tempering", "Thunder Tempering", "acts {}", ({"initiative": 3}, "a little earlier"), ({"initiative": 6}, "earlier"),
       ({"initiative": 10}, "much earlier")),
    _t("still_heart", "Still Heart", "mental resistance +{}", *(({"resist_mental": n}, f"{n} %") for n in (10, 20, 30))),
)
TECHNIQUE_BY_KEY = {t.key: t for t in TECHNIQUES}
DEFAULT_TECHNIQUE = {"mage": "open_meridians", "priest": "open_meridians", "alchemist": "open_meridians",
                     "psionic": "open_meridians", "bishop": "open_meridians", "fighter": "iron_skin", "valkyrie": "iron_skin",
                     "lord": "iron_skin", "samurai": "iron_skin", "monk": "iron_skin"}        # everybody else: Jade Bones


def split(race: str) -> tuple[str, str]:
    """"yao:fox" -> ("yao", "fox"); a people alone has no second part."""
    people, _, blood = race.partition(":")
    return people, blood


def takes_bloodline(race: str) -> bool:
    p = PEOPLE.get(race)
    return p is not None and p.blood == "any"


def blood_attributes(race: str, blood: str | None) -> dict[str, int]:
    """What a bloodline does to the attributes of a new character; empty for an ancestry, which is in ``PEOPLE``."""
    p, b = PEOPLE.get(race), BLOOD_BY_KEY.get(blood or "")
    if p is None or b is None or not p.weight:
        return {}
    return {**{a: p.weight for a in b.up}, **{a: -p.weight for a in b.down}}


def stage_words(blood: Blood, stage: int) -> str:
    """What a blood gives at a stage, the gift first. Stage 0: what a half has while it sleeps."""
    words = {"health": "no disease", "physical": "blows {} % weaker", "poison": "poison {} % shorter",
             "resist_all": "resistance to all magic {:+d} %"}
    mods = blood.mods[stage - 1] if stage else blood.asleep
    out = [blood.texts[stage - 1]] if stage else []
    for k, v in mods.items():
        if k == "poison" and v == 100:
            out.append("immune to poison")
        elif k != "ac" and not (stage and k == "physical" and blood.gift == "shell"):        # these are in the gift
            out.append(words[k].format(v) if k in words else f"{k[7:]} resistance {v:+d} %")
    return "; ".join(out)


def fitting_blood(cls, rng) -> str:
    """A bloodline that suits a class, for characters nobody has chosen one for."""
    wants = [a for a in cls.primary if len(a) == 3] + list(cls.requirements)
    weights = [max(1, 4 + 3 * sum(a in b.up for a in wants) - 3 * sum(a in b.down for a in wants)) ** 2 for b in BLOODLINES]
    return rng.choices(BLOODLINES, weights)[0].key
