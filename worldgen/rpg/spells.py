"""The spells, after Wizardry VII: six realms, four spellbooks, seven power levels.

Realms, spell levels, base costs, spellbooks and targets follow Wizardry VII
(checked against two fan-made spell databases that agree on every spell compared).
The numeric effects (dice, durations) are this engine's own.

A spell costs ``cost * power`` spell points of its realm. Its effect is a
small data record that ``magic.cast`` interprets:

  damage     dice per power level; optional ``condition`` with ``chance``
  heal       dice per power level
  stamina    dice per power level
  condition  puts ``condition`` on the targets for ``turns`` (dice), strength = power
  cure       removes ``conditions``
  buff       friendly ``condition`` for ``turns``; strength = ``per_power`` * power
  ward       resistance against the realm ``against`` (``all`` for every realm), 10 percent per power
  kill       kills outright unless resisted; ``kinds`` limits it (undead, demon)
  cloud      stays on a group for 2 + power rounds; each round ``dice`` damage,
             optionally ``condition`` or ``kill``
  drain      damage that also heals the caster
  summon     calls a creature of level ``level_per_power`` * power to the caster's side
  resurrect  raises the dead
  purify     removes clouds from the caster's side
  utility    no effect in combat; the game layer acts on ``what``
"""
from __future__ import annotations

from dataclasses import dataclass, field

from . import rules as R
from .skills import FAMILY_SKILLS

_BOOKS = {"M": "thaumaturgy", "P": "theology", "A": "alchemy", "S": "theosophy"}
SPELLBOOKS = tuple(_BOOKS.values())
TARGETS = ("one", "group", "groupN", "all", "ally", "party", "self", "cloud", "none")


@dataclass(frozen=True)
class Spell:
    key: str
    name: str
    realm: str
    level: int                      # 1..7
    cost: int                       # spell points per power level
    books: tuple[str, ...]
    target: str                     # see TARGETS; groupN: up to 2 + power creatures of a group
    kind: str
    params: dict = field(default_factory=dict)

    @property
    def family(self) -> str:
        """The skill the spell is cast with and practises: one per realm."""
        return FAMILY_SKILLS[self.realm]

    @property
    def hostile(self) -> bool:
        return self.target in ("one", "group", "groupN", "all", "cloud")

    @property
    def combat(self) -> bool:
        return self.kind != "utility"

    def describe(self) -> str:
        p = self.params
        if self.kind in ("damage", "drain"):
            s = f"{p['dice']} {self.realm} damage per power level"
            if p.get("condition"):
                s += f", may leave the target {p['condition']}"
            return s
        if self.kind == "heal":
            return f"heals {p['dice']} hit points per power level"
        if self.kind == "stamina":
            return f"restores {p['dice']} stamina per power level"
        if self.kind == "condition":
            return f"leaves the targets {p['condition']}"
        if self.kind == "cure":
            return "cures " + ", ".join(p["conditions"])
        if self.kind == "buff":
            return f"{p['condition']} for a while"
        if self.kind == "ward":
            return f"shields against {p['against']} magic"
        if self.kind == "kill":
            return "kills outright" + (f" ({', '.join(p['kinds'])} only)" if p.get("kinds") else "")
        if self.kind == "cloud":
            return "a cloud that lingers and harms everyone in it each round"
        if self.kind == "summon":
            return "summons a creature to fight for the caster"
        if self.kind == "resurrect":
            return "raises the dead"
        if self.kind == "purify":
            return "clears clouds away"
        return p.get("what", "")


# What the player reads where it is not the old name, from which the key is made: "Energy Blast" is "energy_blast"
# in saved games and in the tables of items and monsters.
_CALLED = {
    "Energy Blast": "Flying Spark",
    "Psionic Fire": "Soul Fire",
    "Fireball": "Fire Crow",
    "Dazzling Lights": "Lantern Dance",
    "Lightning": "Heavenly Thunder",
    "Prismic Missile": "Five Colour Arrows",
    "Nuclear Blast": "Nine Suns",
    "Chilling Touch": "Frost Palm",
    "Stamina": "Circulate Qi",
    "Restfull": "Restful Breath",
    "Iceball": "Ice Lotus",
    "Superman": "Vajra Body",
    "Deepfreeze": "Glacial Coffin",
    "Draining Cloud": "Qi-Draining Mist",
    "Missile Shield": "Arrow Ward",
    "Shrill Sound": "Crane's Cry",
    "Air Pocket": "Breath Ward",
    "Toxic Vapors": "Poison Mist",
    "Asphyxiation": "Stolen Breath",
    "Deadly Air": "Deadly Miasma",
    "Levitate": "Cloud Step",
    "Armor Shield": "Iron Shirt",
    "Direction": "Find North",
    "Knock-Knock": "Open Gate",
    "Blades": "Rain of Swords",
    "Armorplate": "Golden Bell",
    "Web": "Spider Silk",
    "Armormelt": "Melt Armour",
    "Whipping Rocks": "Flying Stones",
    "Crush": "Mountain Press",
    "Create Life": "Wake Puppet",
    "Mental Attack": "Soul Needle",
    "Cure Lesser Cnd.": "Cure Minor Ills",
    "Divine Trap": "Sense Trap",
    "Watchbells": "Temple Bells",
    "Hold Monsters": "Binding Seal",
    "Psionic Blast": "Soul Shock",
    "Wizard's Eye": "Crane's Eye",
    "Spooks": "Parade of Ghosts",
    "Mind Flay": "Shatter Souls",
    "Make Wounds": "Wounding Word",
    "Magic Missile": "Flying Swords",
    "Dispel Undead": "Lay Ghosts",
    "Enchanted Blade": "Blessed Blade",
    "Blink": "Shadow Step",
    "Magic Screen": "Eight Trigrams Ward",
    "Conjuration": "Call Spirit",
    "Anti-Magic": "Seal Magic",
    "Healfull": "Healing Rain",
    "Lifesteal": "Drink Life",
    "Astral Gate": "Banish Demon",
    "Zap Undead": "Sunlight Seal",
    "Fire Shield": "Fire Ward",
    "Ice Shield": "Ice Ward",
}
# the four spellbooks, for the player
BOOK_NAMES = {"thaumaturgy": "talisman arts", "theology": "temple rites", "alchemy": "pill arts", "theosophy": "soul arts"}


def _s(name, realm, level, cost, books, target, kind, **params) -> Spell:
    assert realm in R.REALMS and target in TARGETS and 1 <= level <= 7, name
    key = name.lower().replace("'", "").replace("-", "_").replace(" ", "_").replace(".", "")
    return Spell(key, _CALLED.get(name, name), realm, level, cost, tuple(_BOOKS[b] for b in books), target, kind, params)


def _dmg(dice, **kw):
    return dict(dice=dice, **kw)


def _cond(condition, turns="2d4", **kw):
    return dict(condition=condition, turns=turns, **kw)


SPELLS: list[Spell] = [
    # ---------------------------------------------------------------- fire
    _s("Energy Blast", "fire", 1, 2, "M", "one", "damage", **_dmg("1d7")),
    _s("Blinding Flash", "fire", 2, 3, "A", "groupN", "condition", **_cond(R.BLINDED)),
    _s("Psionic Fire", "fire", 2, 4, "S", "groupN", "damage", **_dmg("1d5")),
    _s("Fireball", "fire", 3, 6, "M", "groupN", "damage", **_dmg("1d6+1")),
    _s("Fire Shield", "fire", 3, 8, "M", "party", "ward", against="fire"),
    _s("Dazzling Lights", "fire", 3, 6, "S", "groupN", "condition", **_cond("random", "1d4+1")),
    _s("Fire Bomb", "fire", 4, 8, "A", "groupN", "damage", **_dmg("1d8+1")),
    _s("Lightning", "fire", 5, 8, "P", "groupN", "damage", **_dmg("1d10")),
    _s("Prismic Missile", "fire", 5, 9, "M", "groupN", "damage", **_dmg("1d6"), condition="random", chance=40),
    _s("Firestorm", "fire", 6, 12, "M", "cloud", "cloud", dice="1d8"),
    _s("Nuclear Blast", "fire", 7, 16, "M", "all", "damage", **_dmg("2d6+1")),
    # --------------------------------------------------------------- water
    _s("Chilling Touch", "water", 1, 2, "M", "one", "damage", **_dmg("1d6")),
    _s("Stamina", "water", 1, 2, "PAS", "ally", "stamina", dice="2d6"),
    _s("Terror", "water", 1, 3, "MS", "group", "condition", **_cond(R.AFRAID)),
    _s("Weaken", "water", 2, 4, "MS", "groupN", "condition", **_cond(R.WEAKENED, "2d4+2")),
    _s("Slow", "water", 2, 4, "PS", "groupN", "condition", **_cond(R.SLOWED, "2d4+2")),
    _s("Haste", "water", 3, 5, "PS", "party", "buff", **_cond(R.HASTED, "2d4+2"), per_power=1),
    _s("Cure Paralysis", "water", 3, 6, "PAS", "ally", "cure", conditions=(R.PARALYZED,)),
    _s("Ice Shield", "water", 3, 8, "M", "party", "ward", against="water"),
    _s("Restfull", "water", 3, 8, "P", "party", "stamina", dice="2d6"),
    _s("Iceball", "water", 4, 8, "M", "groupN", "damage", **_dmg("1d8+1")),
    _s("Paralyze", "water", 4, 5, "PS", "one", "condition", **_cond(R.PARALYZED, "1d4+1")),
    _s("Superman", "water", 4, 7, "P", "ally", "buff", **_cond(R.EMPOWERED, "2d4+2"), per_power=1),
    _s("Deepfreeze", "water", 5, 6, "M", "one", "damage", **_dmg("2d8")),
    _s("Draining Cloud", "water", 5, 8, "A", "cloud", "cloud", dice="1d4", stamina="1d6"),
    _s("Cure Disease", "water", 5, 12, "PA", "ally", "cure", conditions=(R.DISEASED,)),
    # ----------------------------------------------------------------- air
    _s("Poison", "air", 1, 2, "A", "one", "damage", **_dmg("1d4"), condition=R.POISONED, chance=70),
    _s("Missile Shield", "air", 2, 5, "M", "party", "buff", **_cond("missile_shield", "3d4"), per_power=10),
    _s("Shrill Sound", "air", 2, 3, "MS", "group", "damage", **_dmg("1d5")),
    _s("Stink Bomb", "air", 3, 4, "MA", "group", "damage", **_dmg("1d6"), condition=R.NAUSEATED, chance=50),
    _s("Air Pocket", "air", 3, 8, "MA", "party", "ward", against="air"),
    _s("Silence", "air", 3, 4, "PS", "groupN", "condition", **_cond(R.SILENCED, "2d4+2")),
    _s("Poison Gas", "air", 4, 7, "A", "cloud", "cloud", dice="1d3", condition=R.POISONED, chance=50),
    _s("Cure Poison", "air", 4, 8, "PA", "ally", "cure", conditions=(R.POISONED,)),
    _s("Whirlwind", "air", 4, 8, "P", "groupN", "damage", **_dmg("1d8+1")),
    _s("Purify Air", "air", 5, 10, "PA", "party", "purify"),
    _s("Deadly Poison", "air", 5, 8, "A", "one", "kill", otherwise=R.POISONED),
    _s("Levitate", "air", 5, 12, "M", "party", "utility", what="softens falls"),
    _s("Toxic Vapors", "air", 6, 8, "A", "cloud", "cloud", dice="1d7"),
    _s("Noxious Fumes", "air", 6, 10, "MA", "groupN", "damage", **_dmg("1d8"), condition=R.NAUSEATED, chance=60),
    _s("Asphyxiation", "air", 6, 12, "MA", "all", "kill", penalty=25, immune=("undead", "construct", "elemental")),
    _s("Deadly Air", "air", 7, 16, "A", "all", "damage", **_dmg("2d6")),
    _s("Death Cloud", "air", 7, 20, "A", "cloud", "cloud", dice="0", kill=True),
    # --------------------------------------------------------------- earth
    _s("Acid Splash", "earth", 1, 2, "A", "one", "damage", **_dmg("1d7")),
    _s("Itching Skin", "earth", 1, 2, "A", "group", "condition", **_cond(R.IRRITATED)),
    _s("Armor Shield", "earth", 1, 2, "M", "ally", "buff", **_cond("armored", "3d4"), per_power=1),
    _s("Direction", "earth", 1, 3, "M", "self", "utility", what="shows the compass direction"),
    _s("Knock-Knock", "earth", 2, 6, "MS", "none", "utility", what="opens a lock"),
    _s("Blades", "earth", 3, 6, "PS", "groupN", "damage", **_dmg("1d7+1")),
    _s("Armorplate", "earth", 3, 6, "P", "party", "buff", **_cond("armored", "3d4"), per_power=1),
    _s("Web", "earth", 3, 7, "MA", "one", "condition", **_cond(R.PARALYZED, "1d4+2")),
    _s("Acid Bomb", "earth", 4, 8, "A", "cloud", "cloud", dice="1d6"),
    _s("Armormelt", "earth", 4, 8, "MS", "groupN", "condition", **_cond("armormelt", "2d4+2")),
    _s("Whipping Rocks", "earth", 3, 6, "MA", "groupN", "damage", **_dmg("1d8+2")),
    _s("Crush", "earth", 4, 9, "MA", "one", "damage", **_dmg("2d10")),
    _s("Create Life", "earth", 5, 10, "A", "self", "summon", level_per_power=2, kinds=("construct",)),
    _s("Cure Stone", "earth", 6, 18, "PA", "ally", "cure", conditions=(R.STONED,)),
    # -------------------------------------------------------------- mental
    _s("Mental Attack", "mental", 1, 3, "S", "one", "damage", **_dmg("1d7"), condition=R.INSANE, chance=20),
    _s("Sleep", "mental", 1, 3, "MAS", "groupN", "condition", **_cond(R.ASLEEP, "1d4+2")),
    _s("Bless", "mental", 1, 4, "PS", "party", "buff", **_cond(R.BLESSED, "3d4"), per_power=1),
    _s("Charm", "mental", 1, 5, "PAS", "one", "condition", **_cond(R.CHARMED, "1d4+2")),
    _s("Cure Lesser Cnd.", "mental", 2, 4, "PAS", "ally", "cure", conditions=R.LESSER_CONDITIONS),
    _s("Divine Trap", "mental", 2, 4, "PS", "none", "utility", what="reveals the trap on a chest"),
    _s("Detect Secret", "mental", 2, 5, "MS", "self", "utility", what="senses hidden things nearby"),
    _s("Identify", "mental", 2, 8, "PS", "none", "utility", what="names a creature or an item"),
    _s("Confusion", "mental", 2, 6, "AS", "group", "condition", **_cond(R.INSANE, "1d4+1")),
    _s("Watchbells", "mental", 2, 5, "MS", "party", "cure", conditions=(R.ASLEEP,)),
    _s("Hold Monsters", "mental", 3, 6, "PS", "groupN", "condition", **_cond(R.PARALYZED, "1d4+1")),
    _s("Mindread", "mental", 3, 8, "S", "self", "utility", what="reads the thoughts of someone you speak with"),
    _s("Sane Mind", "mental", 3, 10, "PS", "ally", "cure", conditions=(R.INSANE, R.CHARMED, R.AFRAID)),
    _s("Psionic Blast", "mental", 4, 8, "S", "groupN", "damage", **_dmg("1d7+1"), condition=R.INSANE, chance=20),
    _s("Illusion", "mental", 4, 10, "S", "self", "summon", level_per_power=2, kinds=("illusion",)),
    _s("Wizard's Eye", "mental", 4, 10, "MS", "self", "utility", what="shows the surroundings from above"),
    _s("Spooks", "mental", 4, 7, "MS", "all", "condition", **_cond(R.AFRAID, "1d4+2")),
    _s("Death", "mental", 5, 10, "PS", "one", "kill"),
    _s("Locate Object", "mental", 6, 8, "PS", "self", "utility", what="finds buried or hidden items"),
    _s("Mind Flay", "mental", 7, 18, "S", "all", "damage", **_dmg("2d6"), condition=R.INSANE, chance=30),
    _s("Find Person", "mental", 7, 16, "PS", "self", "utility", what="finds a person and parties nearby"),
    # -------------------------------------------------------------- divine
    _s("Heal Wounds", "divine", 1, 4, "PAS", "ally", "heal", dice="1d8"),
    _s("Make Wounds", "divine", 1, 3, "P", "one", "damage", **_dmg("1d8")),
    _s("Magic Missile", "divine", 2, 4, "M", "groupN", "damage", **_dmg("1d7")),
    _s("Dispel Undead", "divine", 2, 7, "P", "groupN", "kill", kinds=("undead",), bonus=30),
    _s("Enchanted Blade", "divine", 2, 4, "P", "party", "buff", **_cond(R.ENCHANTED, "3d4"), per_power=1),
    _s("Blink", "divine", 3, 7, "MS", "self", "buff", **_cond(R.BLINKING, "1d4+1"), per_power=1),
    _s("Magic Screen", "divine", 4, 8, "M", "party", "ward", against="all"),
    _s("Conjuration", "divine", 4, 10, "MP", "self", "summon", level_per_power=3, kinds=("elemental",)),
    _s("Anti-Magic", "divine", 5, 7, "M", "group", "condition", **_cond("antimagic", "2d4+2")),
    _s("Remove Curse", "divine", 5, 10, "P", "ally", "utility", what="lifts the curse from worn items"),
    _s("Healfull", "divine", 5, 12, "P", "party", "heal", dice="1d8"),
    _s("Lifesteal", "divine", 6, 12, "PS", "one", "drain", dice="2d8"),
    _s("Astral Gate", "divine", 6, 8, "MP", "groupN", "kill", kinds=("demon",), bonus=20),
    _s("Zap Undead", "divine", 6, 15, "M", "one", "damage", **_dmg("4d8"), kinds=("undead",)),
    _s("Recharge", "divine", 6, 15, "MP", "none", "utility", what="restores the charges of an item, may destroy it"),
    _s("Word of Death", "divine", 7, 18, "P", "all", "damage", **_dmg("2d6+2")),
    _s("Resurrection", "divine", 7, 20, "MPS", "ally", "resurrect"),
    _s("Death Wish", "divine", 7, 20, "P", "all", "kill", penalty=15),
]
SPELL_BY_KEY = {s.key: s for s in SPELLS}
RANDOM_MALADIES = (R.BLINDED, R.NAUSEATED, R.AFRAID, R.ASLEEP, R.IRRITATED, R.SLOWED)


def spell(key: str) -> Spell:
    k = key.lower().replace("'", "").replace("-", "_").replace(" ", "_").replace(".", "")
    try:
        return SPELL_BY_KEY[k]
    except KeyError:
        raise KeyError(f"unknown spell {key!r}") from None


def spells_of(book: str, max_level: int = 7) -> list[Spell]:
    return [s for s in SPELLS if book in s.books and s.level <= max_level]


def families_of(book: str) -> tuple[str, ...]:
    """The spell families a spellbook draws from."""
    return tuple(f for f in FAMILY_SKILLS.values() if any(s.family == f for s in SPELLS if book in s.books))
