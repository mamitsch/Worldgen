"""Monsters as combatants.

Creature *species* (which animals and monsters exist, where they live, their
level) are defined by the fauna stage in ``worldgen.data.fauna``. This module
turns a species into the numbers combat needs. ``MonsterTemplate.derive``
fills in everything from level, size and kind, so a species needs no combat
data of its own; anything it does specify wins.

Monster level and character level are the same scale: a group of level N
monsters is a fair fight for a party of level N characters.
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field, replace

from ..data.behavior import nature_of
from ..data.aspects import BY_ASPECT
from ..data.lore import called
from . import rules as R
from .actor import Actor, AttackProfile
from .rules import DEFAULT_RULES, REALMS, Dice, Rules, clamp
from .spells import SPELL_BY_KEY, Spell, spell as get_spell

SIZES = ("tiny", "small", "medium", "large", "huge")
SIZE_MIGHT = (0.6, 0.8, 1.0, 1.25, 1.6)     # hit points and damage by size
_HIT_DIE = {"tiny": 4, "small": 6, "medium": 8, "large": 10, "huge": 12}

# per kind: armour bonus, speed bonus, resistances, immunities, natural attacks
_KIND = {
    "animal": dict(attacks=("bite", "claw")),
    "giant": dict(ac=1, attacks=("bash", "kick")),
    "animal_person": dict(attacks=("swing", "bite")),
    "humanoid": dict(attacks=("swing",)),
    "outlaw": dict(attacks=("swing", "thrust")),
    "monster": dict(ac=1, attacks=("claw", "bite")),
    "insect": dict(ac=2, attacks=("sting", "bite"), venom=R.POISONED),
    "plant": dict(speed=-4, resist={"mental": 100, "fire": -20}, attacks=("lash",),
                  immune=(R.ASLEEP, R.AFRAID, R.INSANE, R.BLINDED, R.CHARMED)),
    "slime": dict(ac=-2, speed=-3, resist={"earth": 50, "mental": 60}, attacks=("touch",), venom=R.IRRITATED,
                  immune=(R.BLINDED, R.ASLEEP, R.AFRAID, R.CHARMED), nocrit=True),
    "undead": dict(ac=1, resist={"mental": 80, "water": 30, "divine": -20}, attacks=("claw", "touch"),
                   venom=R.PARALYZED, immune=(R.POISONED, R.ASLEEP, R.DISEASED, R.AFRAID, R.NAUSEATED, R.CHARMED),
                   nocrit=True),
    "construct": dict(ac=3, speed=-2, resist={r: 30 for r in REALMS} | {"mental": 100}, attacks=("bash",),
                      immune=(R.POISONED, R.ASLEEP, R.DISEASED, R.AFRAID, R.NAUSEATED, R.INSANE, R.CHARMED,
                              R.IRRITATED), nocrit=True),
    "elemental": dict(ac=2, resist={r: 40 for r in REALMS}, attacks=("bash",),
                      immune=(R.POISONED, R.DISEASED, R.NAUSEATED, R.STONED), nocrit=True),
    "illusion": dict(ac=2, resist={"mental": 50}, attacks=("claw",), immune=(R.POISONED, R.DISEASED), nocrit=True),
    "demon": dict(ac=2, speed=1, resist={"fire": 60, "mental": 30, "divine": -10}, attacks=("claw", "bite"),
                  spells=("fireball", "terror", "weaken"), immune=(R.AFRAID,)),
    "dragon": dict(ac=3, resist={"fire": 70, "mental": 30}, attacks=("bite", "claw"), breath="fire",
                   spells=("fireball", "terror"), immune=(R.AFRAID, R.ASLEEP)),
    # what a creature is made of, listed after its kind: these resistances count
    "fire": dict(resist={"fire": 75, "water": -30}, realm="fire"),
    "frost": dict(resist={"water": 75, "fire": -30}, realm="water"),
    "stone": dict(resist={"earth": 75, "air": -30}, realm="earth"),
    "storm": dict(resist={"air": 75, "earth": -30}, realm="air"),
}
_DEFAULT_KIND = dict(attacks=("bite",))

# balance of derived stat blocks (tuned by simulation, see tests/test_rpg.py)
BREATH_FROM = 8            # level from which dragons, and loners of some aspects, breathe
HP_BASE, HP_PER_LEVEL = 5.0, 7.0
DMG_BASE, DMG_PER_LEVEL = 1.2, 1.9
TOUGH_PACK, TOUGH_MIN, TOUGH_MAX, TOUGH_DMG_MAX = 2.5, 0.7, 2.5, 1.6
XP_SHARE = 0.155           # of the experience a fighter needs for the next level, per ordinary monster
XP_EARLY = 0.18            # the same for monsters of level 1 and 2, whose packs are small


def _xp_step(level: int, rules: Rules = DEFAULT_RULES) -> int:
    """Experience a class with base 1000 needs to go from ``level`` to the next."""
    k = rules.xp_double_until
    top = 1000 * 2 ** (k - 2)
    if level >= k:
        return top // 2
    return 1000 * 2 ** (level - 2) if level >= 2 else 1000


@dataclass(frozen=True)
class MonsterAttack:
    name: str
    mode: str = "bite"
    damage: Dice = Dice(1, 4, 0)
    to_hit: int = 0
    reach: int = R.SHORT
    attacks: int = 1
    condition: str | None = None
    chance: int = 0
    realm: str | None = None
    area: bool = False          # breath: hits a whole group


@dataclass(frozen=True)
class MonsterTemplate:
    key: str
    name: str
    level: int
    kinds: tuple[str, ...] = ("monster",)
    size: str = "medium"
    hp: Dice = Dice(1, 8, 0)
    ac: int = 10
    speed: int = 8
    attacks: tuple[MonsterAttack, ...] = ()
    resist: dict = field(default_factory=dict)
    spells: tuple[str, ...] = ()
    power: int = 1
    group: tuple[int, int] = (1, 1)
    xp: int = 10
    immune: tuple[str, ...] = ()
    crit_immune: bool = False
    deathless: bool = False              # boss or unique: a killing blow is only a grievous wound
    regeneration: int = 0
    actions: int = 1                     # turns per round; more than one only for bosses
    resolve: int = 0                     # percent chance per round to throw off what holds it (see SHACKLES)
    rally: tuple[str, ...] = ()          # commands it can give its followers, see ``rally``
    aspect: str = ""                     # see ``data.aspects``
    temperament: str = ""                # timid, normal, hunter or territorial; empty: as its species is

    @property
    def nature(self) -> str:
        return self.temperament or nature_of(self.key, self.kinds[0] if self.kinds else "monster")

    # ------------------------------------------------------------------ derive
    @staticmethod
    def derive(key: str, level: int, kinds=("monster",), size: str = "medium", name: str | None = None,
               group=(1, 1), toughness: float | None = None, **override) -> "MonsterTemplate":
        """A full stat block from level, kinds and size. ``override`` replaces single fields;
        ``hp`` and attack ``damage`` may be given as dice strings."""
        kinds = tuple(kinds) if not isinstance(kinds, str) else (kinds,)
        level = max(1, int(level))
        si = SIZES.index(size)
        group = tuple(group)
        k = {}
        for kind in kinds:
            for field_, v in _KIND.get(kind, {}).items():
                if field_ == "resist":
                    k.setdefault("resist", {}).update(v)
                elif field_ == "immune":
                    k["immune"] = tuple(k.get("immune", ())) + tuple(v)
                else:
                    k.setdefault(field_, v)
        if not any(kind in _KIND for kind in kinds):
            k = dict(_DEFAULT_KIND)
        flying = "flying" in kinds
        # Solitary creatures are tougher than pack animals of the same level, so that
        # "level N" means the same danger whether one troll or six wolves turn up.
        pack = (group[0] + min(group[1], 6)) / 2
        tough = toughness if toughness is not None else clamp(TOUGH_PACK / pack, TOUGH_MIN, TOUGH_MAX)
        mult = SIZE_MIGHT[si]
        mean_hp = max(2.0, (HP_BASE + HP_PER_LEVEL * (level - 1) * (1 + level / 80)) * mult * tough)
        n_dice = max(1, round(mean_hp / 5))
        hp = Dice(n_dice, 4, max(0, round(mean_hp - n_dice * 2.5)))
        ac = round(10 - level * 0.55 - k.get("ac", 0) - flying - (si == 0) + (si == 4))
        speed = clamp(8 + level // 4 + k.get("speed", 0) + 3 * flying + (2 - si), 1, 20)
        resist = {r: min(60, level * 2) for r in REALMS}
        for r, v in k.get("resist", {}).items():
            resist[r] = resist.get(r, 0) + v
        n = clamp(1 + level // 6 + (tough >= 1.8), 1, 4)
        per_round = (DMG_BASE + DMG_PER_LEVEL * (level - 1)) * mult * min(tough, TOUGH_DMG_MAX)
        per_hit = max(1.2, per_round / n)
        d_n = max(1, round(per_hit / 9))
        d_sides = clamp(round(per_hit * 0.8 / d_n * 2 - 1), 2, 12)       # four fifths of a blow is rolled
        dmg = Dice(d_n, d_sides, max(0, round(per_hit - d_n * (d_sides + 1) / 2)))
        modes = k.get("attacks", ("bite",))
        attacks = []
        venom = k.get("venom")
        for i, mode in enumerate(modes[:2]):
            first = i == 0
            d = dmg if first else Dice(dmg.n, max(2, dmg.sides - 1), dmg.bonus)
            cond = venom if venom and level >= 3 and (not first or len(modes) == 1 or mode == "sting") else None
            attacks.append(MonsterAttack(mode, mode, d, 0, R.SHORT, n if first else max(1, n - 1), cond,
                                         20 + level if cond else 0,
                                         "air" if cond == R.POISONED else "earth" if cond else None))
        if k.get("breath") and level >= BREATH_FROM:
            attacks.append(MonsterAttack("breath", "breath", Dice(max(1, round(per_round / 10)), 6, 0), 0, R.LONG, 1,
                                         realm=k.get("realm", k["breath"]), area=True))
        spells = tuple(s for s in k.get("spells", ()) if level >= 6)
        base = MonsterTemplate(
            key=key, name=name or called(key).title(), level=level, kinds=kinds, size=size,
            hp=hp, ac=ac, speed=speed, attacks=tuple(attacks), resist=resist, spells=spells,
            power=clamp(1 + level // 8, 1, 7), group=tuple(group),
            xp=max(5, int((XP_EARLY if level <= 2 else XP_SHARE) * _xp_step(level) * mult * tough)),
            immune=tuple(dict.fromkeys(k.get("immune", ()))), crit_immune=bool(k.get("nocrit")),
            regeneration=1 if "troll" in key else 0)
        if "hp" in override:
            override["hp"] = Dice.parse(override["hp"])
        if "attacks" in override:
            override["attacks"] = tuple(_attack(a) for a in override["attacks"])
        return replace(base, **override) if override else base

    @staticmethod
    def from_creature(creature, **override) -> "MonsterTemplate":
        """Adapter for the fauna stage: accepts a ``worldgen.data.fauna.Creature`` (or any
        object or dict with ``key`` and ``level``; ``kind``/``kinds``, ``medium``, ``weight``,
        ``size`` and ``group`` are used when present)."""
        get = creature.get if isinstance(creature, dict) else lambda n, d=None: getattr(creature, n, d)
        kinds = get("kinds") or (get("kind") or "monster",)
        kinds = [kinds] if isinstance(kinds, str) else list(kinds)
        medium = get("medium")
        if medium == "air" and "flying" not in kinds:
            kinds.append("flying")
        if medium == "water" and "aquatic" not in kinds:
            kinds.append("aquatic")
        if get("element"):
            kinds.append(get("element"))
        size = get("size")
        if size not in SIZES:
            size = guess_size(get("key"), kinds, override.get("level") or get("level") or 1)
        fields = {f: get(f) for f in ("hp", "ac", "speed", "attacks", "resist", "spells", "power", "xp")
                  if get(f) is not None}
        fields.update(override)
        level = fields.pop("level", None) or get("level") or 1      # a placed individual may differ from its species
        return MonsterTemplate.derive(get("key"), level, kinds, size, get("name"),
                                      get("group") or (1, 1), **fields)

    def spawn(self, rng: random.Random, name: str | None = None) -> "Monster":
        return Monster(self, rng, name)

    def spawn_group(self, rng: random.Random, count: int | None = None) -> list["Monster"]:
        n = count if count is not None else rng.randint(*self.group)
        return [Monster(self, rng, f"{self.name} {i + 1}" if n > 1 else self.name) for i in range(n)]


def varied(t: MonsterTemplate, aspect: str) -> MonsterTemplate:
    """The same monster with an aspect (``data.aspects``): "flame", "frost" ... An empty one changes nothing."""
    if not aspect:
        return t
    a = BY_ASPECT[aspect]

    def times(d: Dice, f: float) -> Dice:
        return Dice(d.n, d.sides, max(0, d.bonus + round(d.mean * (f - 1))))

    blows = [replace(b, damage=times(b.damage, a.damage)) for b in t.attacks]
    if a.condition and blows and not blows[0].condition:
        blows[0] = replace(blows[0], condition=a.condition, chance=a.chance, realm=a.realm)
    if a.breath and t.level >= BREATH_FROM and t.group[1] <= 2 and blows and not any(b.area for b in blows):
        per_round = blows[0].damage.mean * blows[0].attacks
        blows.append(MonsterAttack("breath", "breath", Dice(max(1, round(per_round / 10)), 6, 0), 0, R.LONG, 1, realm=a.realm, area=True))
    return replace(t, name=f"{aspect.capitalize()} {t.name}", aspect=aspect, hp=times(t.hp, a.hp), ac=t.ac - a.ac,
                   speed=clamp(t.speed + a.speed, 1, 20), attacks=tuple(blows),
                   resist={**t.resist, **{r: t.resist.get(r, 0) + v for r, v in a.resist.items()}}, xp=round(t.xp * a.xp))


_SIZE_WORDS = {
    "tiny": ("hare", "rat", "bat", "sprite", "pixie", "wisp", "bird", "toad", "frog", "squirrel", "beetle", "moth"),
    "small": ("kobold", "fox", "cat", "raven", "slime", "imp", "gremlin", "badger", "snake", "rattkin", "monkey",
              "hawk", "owl", "crow", "weasel", "leech"),
    "large": ("giant", "ogre", "troll", "bear", "minotaur", "elk", "moose", "horse", "ettin", "cyclops", "gorilla",
              "lion", "tiger", "yeti", "golem", "rhino", "crocodile", "alligator", "shark", "wyvern", "griffon"),
    "huge": ("dragon", "colossus", "titan", "elephant", "whale", "serpent", "juggernaut", "roc", "hydra", "kraken",
             "mammoth", "wurm"),
}


def guess_size(key: str, kinds, level: int) -> str:
    """Size from the creature's name and kind, for species that carry no size."""
    for size in ("huge", "large", "tiny", "small"):
        if any(w in key for w in _SIZE_WORDS[size]):
            if size in ("tiny", "small") and "giant" in key:
                return "medium" if size == "tiny" else "large"
            return size
    if "dragon" in kinds:
        return "huge" if level >= 14 else "large"
    if "giant" in kinds or ("demon" in kinds and level >= 12) or ("construct" in kinds and level >= 10):
        return "large"
    return "medium"


def _attack(a) -> MonsterAttack:
    if isinstance(a, MonsterAttack):
        return a
    a = dict(a)
    a["damage"] = Dice.parse(a.get("damage", "1d4"))
    if isinstance(a.get("reach", 0), str):
        a["reach"] = R.RANGE_BY_NAME[a["reach"]]
    if "range" in a:
        r = a.pop("range")
        a["reach"] = R.RANGE_BY_NAME[r] if isinstance(r, str) else r
    a.setdefault("mode", a.get("name", "bite"))
    return MonsterAttack(**a)


class Monster(Actor):
    def __init__(self, template: MonsterTemplate, rng: random.Random, name: str | None = None):
        self._init_actor()
        self.template = template
        self.name = name or template.name
        self.level = template.level
        self.max_hp = self.hp = max(1, template.hp.roll(rng))
        self.max_stamina = self.stamina = 20 + 4 * template.level
        self.kinds = frozenset(template.kinds)
        self.immune = frozenset(template.immune)
        self.abilities = frozenset({"regeneration"} if template.regeneration else ())
        self.mana = template.level * 3 if template.spells else 0

    def attr(self, key: str) -> int:
        if key == "spd":
            v = self.template.speed
        else:
            v = min(20, 8 + self.level // 2)
        if key in ("str", "dex", "spd"):
            v += 2 * self.strength(R.EMPOWERED) - 2 * self.strength(R.WEAKENED)
        return v

    def base_armor_class(self) -> int:
        return self.template.ac

    def base_resist(self, realm: str) -> int:
        return self.template.resist.get(realm, 0)

    def to_hit_base(self, rules: Rules = DEFAULT_RULES) -> float:
        return rules.base_to_hit + rules.to_hit_per_level * min(self.level, rules.to_hit_level_cap) \
            + max(0, self.level - rules.to_hit_level_cap)

    def attack_profiles(self, rules: Rules = DEFAULT_RULES) -> list[AttackProfile]:
        return [AttackProfile(a.name, a.damage, a.mode, None, a.to_hit, a.reach, a.attacks, 1, 0,
                              a.condition, a.chance, a.realm, a.area) for a in self.template.attacks]

    @property
    def crit_immune(self) -> bool:
        return self.template.crit_immune

    @property
    def deathless(self) -> bool:
        return self.template.deathless

    def castable(self) -> list[Spell]:
        return [s for s in (get_spell(k) for k in self.template.spells) if self.mana >= s.cost]

    def max_power(self, spell: Spell) -> int:
        return min(self.template.power, self.mana // spell.cost)

    def spell_points(self, realm: str) -> int:
        return self.mana

    def pay(self, spell: Spell, power: int) -> None:
        self.mana = max(0, self.mana - spell.cost * power)

    @property
    def xp(self) -> int:
        return self.template.xp


# A few stat blocks to fight against until the fauna stage is merged, and as
# examples of hand-written overrides. Species belong in worldgen.data.fauna.
_D = MonsterTemplate.derive
SAMPLE_MONSTERS = {m.key: m for m in [
    _D("giant_rat", 1, ("animal",), "small", group=(2, 6)),
    _D("bubbly_slime", 1, ("slime",), "small", group=(2, 5)),
    _D("kobold_raider", 2, ("humanoid",), "small", group=(3, 6),
       attacks=[dict(name="spear", mode="thrust", damage="1d6", reach="extended")]),
    _D("wolf", 3, ("animal",), "medium", group=(2, 5)),
    _D("rattkin_thief", 4, ("outlaw",), "small", group=(2, 4),
       attacks=[dict(name="dirk", mode="thrust", damage="1d5+1", to_hit=5),
                dict(name="poison dart", mode="throw", damage="1d3", reach="long", condition=R.POISONED,
                     chance=40, realm="air")]),
    _D("giant_spider", 5, ("insect",), "large", group=(1, 3)),
    _D("zombie", 5, ("undead",), "medium", group=(2, 5), speed=4),
    _D("ogre", 8, ("giant",), "large", group=(1, 3)),
    _D("gargoyle", 9, ("construct", "flying"), "medium", group=(1, 4)),
    _D("fire_sprite", 6, ("elemental", "flying"), "tiny", group=(2, 5), spells=("energy_blast", "fireball")),
    _D("vampire", 12, ("undead",), "medium", spells=("terror", "sleep", "lifesteal"),
       attacks=[dict(name="bite", mode="bite", damage="2d6+3", condition=R.WEAKENED, chance=50, realm="divine")]),
    _D("greater_demon", 15, ("demon",), "large", group=(1, 2)),
    _D("dragon", 18, ("dragon", "flying"), "huge"),
]}
