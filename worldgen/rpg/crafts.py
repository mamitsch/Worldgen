"""The crafts: what can be made from what, how hard it is, and doing it.

    r = recipe("smithing:long_sword:3")                  # a long sword of star iron
    outlook(party, brenna, r, forge=True)                # {"chance": 74, "lacks": [], "obstacle": None, ...}
    done = craft(party, brenna, r, rng, forge=True)      # Work: .ok, .item, .minutes, .text
    craft(party, sil, recipe("enchanting:plus:2"), rng, target=find_target(party, "long_sword"))
    salvage(party, sil, target, rng)                     # break a find down into what it is made of

Six skills (category "craft") belong to it. Mining and Herbalism bring materials in (``play.gather``), the
other four use them up. Everybody can learn them; the materials of the whole party lie on the table together.

A recipe has a level like an item and its ``difficulty`` follows from it. The chance to succeed grows with the
skill above it, and so does the quality of a weapon or a piece of armour. A failure costs half of the materials,
never the piece that was to be enchanted. Nobody can work on things far above their own level. Work that is easy for a crafter teaches nothing.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from ..data.reagents import GRADES, TOP_GRADE, of_grade
from . import forge as F
from .beasts import heroes
from .items import ITEM_BY_KEY, ITEMS, Item
from .loot import hand_out, handed_text, stack_name
from .rules import clamp, stat_bonus
from .skills import SKILL_BY_KEY

CRAFTS = ("smithing", "leatherworking", "brewing", "enchanting")
ATTEMPT_BELOW = 20                      # a crafter can try what is at most this much too hard
MASTERY = 4                             # nobody works on things more than this many levels above their own
CHANCE_AT_PAR, CHANCE_PER_POINT = 70, 2     # percent when skill and difficulty are equal; per point above or below
QUALITY_AT = (10, 25, 40)               # points above the difficulty, luck included, for fine, superior and masterwork
QUALITY_LUCK = 20
LOST = 0.5                              # share of the materials a failure costs
TRANSMUTE = 6                           # pieces of one grade for one of the next
TEACHES_WITHIN = (12, 30)               # work this far below the skill teaches fully, or a little
HIRED_SKILL = {1: 20, 2: 50, 3: 85}    # of the craftsmen of a village, a town, a city
HIRED_FROM = {"smithing": 1, "leatherworking": 1, "brewing": 2, "enchanting": 3}
HIRE_PRICE = 5                          # gold times the square of the level; double for an enchantment
GROUPS = {"gland": "any gland or venom"}    # ingredients that several things can serve as


@dataclass(frozen=True)
class Recipe:
    key: str                            # "smithing:long_sword:3", "enchanting:rune:might:2"
    craft: str                          # skill
    name: str
    level: int
    needs: tuple                        # ((material key or group, pieces), ...)
    minutes: int
    makes: str = ""                     # item key; empty: it changes a piece the party has
    count: int = 1
    grade: int = 1
    change: tuple = ()                  # of an enchantment: ("plus", 2) or ("rune", "might", 2)

    @property
    def difficulty(self) -> int:
        return difficulty(self.level)

    @property
    def item(self) -> Item | None:
        return ITEM_BY_KEY[self.makes] if self.makes else None

    @property
    def gear(self) -> bool:
        return bool(self.makes) and self.item.kind in ("weapon", "armor", "shield") and not self.item.stackable


def difficulty(level: int) -> int:
    """Skill at which something of this level is done well: 6 at level 1, 30 at 16, 81 at 48."""
    return round(4 + 1.6 * level)


# ------------------------------------------------------------------ recipes
_BREWS = {      # what: (ingredients, pieces it makes)
    "heal_potion": "healing_herb 2", "moderate_heal_potion": "healing_herb 4", "heavy_heal_potion": "healing_herb 6 mana_root 1",
    "superior_heal_potion": "healing_herb 4 ghost_orchid 2", "supreme_heal_potion": "healing_herb 4 ember_moss 3",
    "balm_of_the_company": "healing_herb 6 sun_moss 4", "elixir_of_life": "sun_moss 2 blood_thorn 3",
    "mana_potion": "mana_root 2", "greater_mana_potion": "mana_root 5", "magic_nectar": "mana_root 6 ghost_orchid 3",
    "elixir_of_mana": "mana_root 8 sun_moss 4", "stamina_potion": "healing_herb 1", "cure_poison_potion": "healing_herb 1 gland 1",
    "cure_lesser_potion": "healing_herb 2", "cure_paralysis_potion": "healing_herb 2 gland 1",
    "cure_disease_potion": "healing_herb 3 gland 2", "cure_stone_potion": "healing_herb 3 gemstone 1",
    "sane_mind_potion": "healing_herb 2 mana_root 1", "haste_potion": "mana_root 1 gland 2",
    "resurrection_powder": "healing_herb 5 ghost_orchid 3 gemstone 1", "draught_of_giants": "mana_root 2 gland 3",
    "ironskin_draught": "ghost_orchid 2 iron_ore 4", "draught_of_heroes": "ember_moss 3 mana_root 3",
    "fire_bomb": "brimstone 1 saltpeter 1", "stink_bomb": "brimstone 1 gland 1", "acid_bomb": "brimstone 1 gland 2",
    "ice_bomb": "saltpeter 2 mana_root 1", "sneeze_powder": "gland 1", "holy_water": "healing_herb 1 silver_ore 1",
    "dragonfire_bomb": "brimstone 3 saltpeter 3 ember_moss 1", "stormglass": "saltpeter 4 sun_moss 1 gemstone 1",
    "star_bomb": "star_iron_ore 1 aether_bloom 1", "powder_shot": "lead_ore 1 saltpeter 1 coal 1",
    "thunder_shot": "lead_ore 1 saltpeter 2 brimstone 1",
}
_SMALL_WARES = {     # ammunition, thrown weapons and settings: (craft, ingredients)
    "arrow": ("leatherworking", "wood 1"), "barbed_arrow": ("leatherworking", "wood 1 iron_ore 1"),
    "poison_arrow": ("leatherworking", "wood 1 gland 1"), "peacemaker": ("leatherworking", "wood 1 silver_ore 1"),
    "mystic_arrow": ("leatherworking", "wood 1 bright_dust 1"), "quarrel": ("smithing", "wood 1 copper_ore 1"),
    "hunter_quarrel": ("smithing", "wood 1 iron_ore 1"), "lightning_bolt": ("smithing", "iron_ore 1 arcane_dust 2"),
    "barbed_stone": ("smithing", "lead_ore 1"), "throwing_knife": ("smithing", "iron_ore 1"),
    "shuriken": ("smithing", "iron_ore 1 tin_ore 1"), "javelin": ("smithing", "wood 1 iron_ore 1"),
    "silver_ring": ("smithing", "silver_ore 2 white_ore 1"), "gold_amulet": ("smithing", "gold_ore 3 gemstone 1"),
}
_PLUS_COST = {1: (1, 2, ""), 2: (1, 5, ""), 3: (2, 4, "gemstone"), 4: (4, 4, "precious_gem"), 5: (5, 5, "precious_gem")}   # grade, essence, gem
_RUNE_GRADE = (0, 1, 3, 5)


def _needs(text: str) -> tuple:
    words = text.split()
    return tuple((k, int(n)) for k, n in zip(words[::2], words[1::2]))


def _gear_needs(it: Item, grade: int) -> tuple:
    """Materials of a weapon, a piece of armour or a shield: heavier pieces take more."""
    stuff, g = F.stuff_of(it), GRADES[grade - 1]
    if stuff == "leather":
        return ((g.hide, clamp(round(it.weight / 1.5), 1, 5)),)
    if stuff == "cloth":
        n = clamp(round(it.weight), 1, 3)
        return (("fibre", 2 * n),) + (((g.essence, n),) if grade > 1 else ())
    if stuff == "wood":
        if it.key == "sling":
            return ((g.hide, 1),)
        staff = it.skill == "pole_staff"
        return (("wood", 3),) + (((g.essence if staff else g.hide), 2),) * (grade > 1 or not staff)
    bars = clamp(round(it.weight / 2.5), 1, 12)
    k = clamp(round(bars * 0.7), 1, 7)
    if grade == 1:
        return (("iron_ore", bars), ("coal", math.ceil(bars / 2)))
    if grade == 2:
        return (("iron_ore", bars), ("coal", math.ceil(bars / 2)), (g.ore, k))
    if grade in (4, 6):                 # an alloy: the metal of the grade before, and what makes it sing
        return ((GRADES[grade - 2].ore, k), (g.ore, math.ceil(k / 2)))
    return ((g.ore, k), ("coal", k))


def _all_recipes() -> dict[str, Recipe]:
    out: list[Recipe] = []
    for it in ITEMS:
        if not F.forgeable(it):
            continue
        who = "smithing" if F.stuff_of(it) == "metal" else "leatherworking"
        for grade in range(1, TOP_GRADE + 1):
            level = max(it.level, GRADES[grade - 1].level)
            made = F.make(it, grade)
            hours = 30 + min(450, it.value // 3) // (1 if who == "smithing" else 2) + 30 * (grade - 1)
            out.append(Recipe(f"{who}:{it.key}:{grade}", who, made.name, level, _gear_needs(it, grade), hours, made.key, 1, grade))
    for key, needs in _BREWS.items():
        it = ITEM_BY_KEY[key]
        out.append(Recipe(f"brewing:{key}", "brewing", it.name, it.level, _needs(needs), 20 + 2 * it.level, key,
                          2 * it.bundle if it.kind == "ammo" else 1))
    for key, (who, needs) in _SMALL_WARES.items():
        it = ITEM_BY_KEY[key]
        out.append(Recipe(f"{who}:{key}", who, it.name, it.level, _needs(needs), 30, key, it.bundle))
    for grade in range(2, TOP_GRADE + 1):
        for family in ("ore", "hide", "herb", "essence"):
            it = ITEM_BY_KEY[of_grade(family, grade)]
            out.append(Recipe(f"brewing:transmute:{it.key}", "brewing", f"Transmute {it.name}", GRADES[grade - 1].level,
                              ((of_grade(family, grade - 1), TRANSMUTE),), 60, it.key, 1, grade))
    for plus, (grade, n, gem) in _PLUS_COST.items():
        out.append(Recipe(f"enchanting:plus:{plus}", "enchanting", f"Enchant to +{plus}", F.PLUS_LEVEL[plus],
                          ((of_grade("essence", grade), n),) + (((gem, 1),) if gem else ()), 60 + 30 * plus,
                          change=("plus", plus)))
    for rune in F.RUNES:
        for rank in (1, 2, 3):
            out.append(Recipe(f"enchanting:rune:{rune.key}:{rank}", "enchanting", f"Rune {rune.name}{F.RANKS[rank]}",
                              F.RUNE_LEVEL[rank], ((of_grade("essence", _RUNE_GRADE[rank]), 4), (rune.gem, 1 + (rank == 3))),
                              60 + 60 * rank, change=("rune", rune.key, rank)))
    assert len({r.key for r in out}) == len(out)
    return {r.key: r for r in out}


RECIPES = _all_recipes()


def recipe(key: str) -> Recipe:
    try:
        return RECIPES[key]
    except KeyError:
        raise KeyError(f"unknown recipe {key!r}") from None


def recipes(craft: str, grade: int | None = None) -> list[Recipe]:
    """The recipes of a craft, easiest first. ``grade`` picks the gear of one grade; 0 what is no gear."""
    return sorted((r for r in RECIPES.values() if r.craft == craft
                   and (grade is None or (r.gear and r.grade == grade if grade else not r.gear))), key=lambda r: (r.level, r.name))


# ---------------------------------------------------------------- materials
def _members(party) -> list:
    return heroes(m for m in (party.members if hasattr(party, "members") else party) if m.alive)


def _serves(key: str) -> list[str]:
    """Item keys that can serve as an ingredient, the cheapest first."""
    if key not in GROUPS:
        return [key]
    return [it.key for it in sorted(ITEMS, key=lambda i: i.value) if it.kind == "trophy" and it.trade == "alchemist"]


def held(party, key: str) -> int:
    """Pieces of an ingredient in the packs of the party."""
    return sum(m.ammo.get(k, 0) for k in _serves(key) for m in _members(party))


def materials(party) -> list[tuple[Item, int]]:
    """Every material the party carries, with how many."""
    total: dict[str, int] = {}
    for m in _members(party):
        for it, n in m.stacks():
            if it.kind == "material":
                total[it.key] = total.get(it.key, 0) + n
    return sorted(((ITEM_BY_KEY[k], n) for k, n in total.items()), key=lambda t: (t[0].trade, t[0].level, t[0].name))


def _spend(party, key: str, n: int) -> None:
    for k in _serves(key):
        for m in _members(party):
            if n > 0 and m.ammo.get(k, 0) > 0:
                n -= m.take(k, n)


def ingredient_name(key: str) -> str:
    return GROUPS.get(key) or ITEM_BY_KEY[key].name


# ------------------------------------------------------------------ targets
@dataclass
class Target:
    """A piece the party has: in the pack of ``owner``, or worn in ``slot``."""
    owner: object
    item: Item
    slot: str | None = None


def targets(party) -> list[Target]:
    """Every single piece the party wears or carries."""
    out = []
    for m in _members(party):
        out += [Target(m, it, slot) for slot, it in m.equipment.items() if it is not None and not it.stackable]
        out += [Target(m, it) for it in dict.fromkeys(m.inventory)]
    return out


def rune_lost(r: Recipe, it: Item) -> str | None:
    """Name of the rune that an enchantment would wipe off a piece, because it carries only one; None if none is lost."""
    if not r.change or r.change[0] != "rune":
        return None
    old = F.parts(it).rune
    return F.RUNE_BY_KEY[old].name if old and old != r.change[1] else None


def find_target(party, key: str) -> Target | None:
    return next((t for t in targets(party) if t.item.key == key), None)


def changed(r: Recipe, it: Item) -> Item | None:
    """What an enchantment makes of a piece; None when it does not take it, or has as much already."""
    if not r.change or it.stackable or it.cursed or it.fated:
        return None
    try:
        now = F.parts(it)
        if r.change[0] == "plus":
            return F.remake(it, plus=r.change[1]) if it.kind in ("weapon", "armor", "shield") and now.plus < r.change[1] else None
        _, rune, rank = r.change
        if it.kind not in F.RUNE_BY_KEY[rune].on or (now.rune == rune and now.rank >= rank):
            return None
        return F.remake(it, rune=rune, rank=rank)
    except KeyError:
        return None


def material_value(r: Recipe) -> float:
    """What the ingredients are worth. A shop pays for self-made goods by this, so crafting for sale earns nothing."""
    return sum(n * ITEM_BY_KEY[_serves(k)[0]].value for k, n in r.needs)


# --------------------------------------------------------------------- work
@dataclass
class Work:
    """What came of an attempt."""
    ok: bool
    text: str
    minutes: int
    item: Item | None = None
    count: int = 0
    owner: object = None
    improved: bool = False              # the crafter learned something
    got: list = field(default_factory=list)       # (Item, pieces) of a salvage


def ability(ch, craft: str) -> int:
    """Skill in a craft, with a little help from the attribute behind it."""
    return ch.skill(craft) + 2 * stat_bonus(ch.attr(SKILL_BY_KEY[craft].attribute))


def chance_of(able: int, hard: int) -> int:
    """Percent chance to bring off something of a difficulty; 0 when it is beyond the crafter."""
    return 0 if able < hard - ATTEMPT_BELOW else int(clamp(CHANCE_AT_PAR + CHANCE_PER_POINT * (able - hard), 5, 100))


def practise(ch, craft: str, level: int, rng) -> bool:
    """Work teaches when it is not too easy, and more the higher its level. True when the skill rose."""
    below = ch.skill(craft) - difficulty(level)
    lessons = 3 + level // 8 if below <= TEACHES_WITHIN[0] else 1 if below <= TEACHES_WITHIN[1] else 0
    return ch.use_skill(craft, rng, lessons=lessons) if lessons else False


def best_crafter(party, craft: str):
    return max(_members(party), key=lambda m: ability(m, craft))


def outlook(party, crafter, r: Recipe, forge: bool = True) -> dict:
    """Whether the work can be done and how it will go: ``obstacle`` None means it can."""
    able = ability(crafter, r.craft)
    chance = chance_of(able, r.difficulty)
    needs = [{"key": k, "name": ingredient_name(k), "need": n, "have": held(party, k)} for k, n in r.needs]
    lacks = [n for n in needs if n["have"] < n["need"]]
    why = None
    if r.craft == "smithing" and not forge:
        why = "needs the forge of a settlement"
    elif r.level > crafter.level + MASTERY:
        why = f"{crafter.name} must be level {r.level - MASTERY}"
    elif not chance:
        why = f"needs {SKILL_BY_KEY[r.craft].name} {r.difficulty - ATTEMPT_BELOW - (able - crafter.skill(r.craft))}"
    elif lacks:
        why = "lacks " + ", ".join(f"{n['need'] - n['have']} {n['name']}" for n in lacks)
    return {"chance": chance, "needs": needs, "lacks": lacks, "obstacle": why, "minutes": r.minutes,
            "difficulty": r.difficulty, "skill": crafter.skill(r.craft)}


def craft(party, crafter, r: Recipe, rng, target: Target | None = None, forge: bool = True, skill: int | None = None,
          to=None) -> Work:
    """Do the work. ValueError when it cannot be started. ``skill``: of a hired hand, who neither fails nor learns.
    ``to``: the member who gets the new piece; None: whoever can use it and has the most room."""
    hired = skill is not None
    look = outlook(party, crafter, r, forge)
    if look["lacks"] or (look["obstacle"] and not hired):
        raise ValueError(f"{r.name}: {look['obstacle'] or 'materials are missing'}")
    result = r.item
    if r.change:
        result = changed(r, target.item) if target is not None else None
        if result is None:
            raise ValueError(f"{r.name}: {target.item.name} does not take it" if target else f"{r.name}: on which piece?")
    who = "The craftsman" if hired else crafter.name
    ok = hired or rng.randint(1, 100) <= look["chance"]
    for key, n in r.needs:
        _spend(party, key, n if ok else math.ceil(n * LOST))
    learned = not hired and practise(crafter, r.craft, r.level, rng)
    note = f" {crafter.name} improves in {SKILL_BY_KEY[r.craft].name}." if learned else ""
    if not ok:
        safe = f" The {target.item.name} is unharmed." if r.change else ""
        return Work(False, f"{who} fails: {r.name}. Half of the materials are lost.{safe}{note}", r.minutes, improved=learned)
    if r.change:
        worth = material_value(r) + _part_with(party, target.item)
        owner = _swap(target, result)
        if hasattr(party, "note_made"):
            party.note_made(result.key, worth)
        return Work(True, f"{who} turns the {target.item.name} into: {result.name}.{note}", r.minutes, result, 1, owner, learned)
    if r.gear and not hired:
        luck = ability(crafter, r.craft) - r.difficulty + rng.randint(-QUALITY_LUCK, QUALITY_LUCK)
        result = F.remake(result, quality=sum(luck >= q for q in QUALITY_AT))
    shares = hand_out(_members(party) if to is None else [to], result, r.count)
    if hasattr(party, "note_made") and result.kind != "material":
        party.note_made(result.key, material_value(r) / r.count, r.count)
    owner = shares[0][0]
    taken = f"{owner.name} takes it." if owner is not None and len(shares) == 1 else handed_text(result, shares)
    return Work(True, f"{who} makes {stack_name(result, r.count)}. {taken}{note}", r.minutes, result, r.count, owner, learned)


def _part_with(party, it: Item) -> float:
    """A piece stops being what it was. What it was worth: its price if found or bought, its materials if self-made."""
    own = party.made_worth(it.key) if hasattr(party, "made_worth") else []
    if own:
        party.forget_made(it.key)
    return min(own[0], it.value) if own else it.value


def _swap(t: Target, new: Item):
    """Put the changed piece where the old one was."""
    if t.slot is not None:
        t.owner.equipment[t.slot] = new
    else:
        t.owner.inventory[t.owner.inventory.index(t.item)] = new
    return t.owner


# --------------------------------------------------------------- hired hands
def hire(r: Recipe, tier: int) -> dict:
    """A craftsman of a settlement (tier 1 village, 2 town, 3 city) works the party's materials for gold:
    sure work, but never better than plain. ``obstacle`` says why nobody here can do it."""
    why = None
    if tier < HIRED_FROM[r.craft]:
        why = f"no such craftsman here; {('any village', 'a town', 'a city')[HIRED_FROM[r.craft] - 1]} has one"
    elif r.difficulty > HIRED_SKILL[tier]:
        why = "beyond the craftsmen of this place"
    return {"price": max(10, round(HIRE_PRICE * r.level ** 2 * (2 if r.change else 1))), "obstacle": why, "skill": HIRED_SKILL[tier]}


# ------------------------------------------------------------------ salvage
def salvage_of(it: Item) -> tuple[str, str, int] | None:
    """(craft, material, pieces) that a piece breaks down into, None when nothing is to be had of it.
    Magic turns to essence, never more than an enchanter would have put in; plain gear gives back a part of its stuff."""
    if it.fated:
        return None
    grade = max(i for i, g in enumerate(GRADES, 1) if g.level <= max(1, it.level))
    if it.kind in ("scroll", "wand") or it.magical and it.kind in ("weapon", "armor", "shield", "accessory"):
        if it.stackable:
            return None
        n = 1 if it.kind == "scroll" else 2 if it.kind == "wand" else max(1, (abs(it.bonus) + 2 * len(it.mods) + 1) // 2)
        return "enchanting", of_grade("essence", grade), n
    if not (F.forgeable(it) or it.base and not it.magical):
        return None
    base = ITEM_BY_KEY[it.base or it.key]
    main, n = _gear_needs(base, F.parts(it).grade)[-1 if F.parts(it).grade == 2 else 0]
    return ("smithing" if F.stuff_of(it) == "metal" else "leatherworking"), main, max(1, n // 2)


def salvage(party, crafter, t: Target, rng) -> Work:
    """Take a carried piece apart. It is gone afterwards; a skilled hand saves more of it."""
    what = salvage_of(t.item)
    if what is None:
        raise ValueError(f"nothing useful can be made of the {t.item.name}")
    if t.slot is not None:
        raise ValueError(f"{t.owner.name} is wearing the {t.item.name}")
    skill, key, n = what
    n += rng.randint(1, 100) <= ability(crafter, skill)
    _part_with(party, t.item)
    t.owner.inventory.remove(t.item)
    it = ITEM_BY_KEY[key]
    shares = hand_out(_members(party), it, n)
    owner = shares[0][0]
    learned = practise(crafter, skill, min(t.item.level, it.level + 6), rng)
    note = f" {crafter.name} improves in {SKILL_BY_KEY[skill].name}." if learned else ""
    if shares[-1][0] is None:
        note = f" {handed_text(it, shares)}{note}"
    return Work(True, f"{crafter.name} takes the {t.item.name} apart: {stack_name(it, n)}.{note}", 20, it, n, owner, learned, [(it, n)])
