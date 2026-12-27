"""Player characters: creation, attributes, skills, spells, equipment, levels.

    hero = create_character("Vi", "yao:tiger", "samurai", sex="female", seed=7)
    hero.gain_xp(5000)            # levels up, opens skill tiers, learns spells
    hero.sheet()                  # everything as plain data
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

from ..core import py_rng
from ..words import a as an
from ..data.reagents import GRADES
from . import bags, lineage, treasures
from . import rules as R
from .actor import Actor, AttackProfile
from .branches import BRANCH_BY_KEY, Branch, branches_of
from .classes import CLASS_BY_KEY, CRAFT_TALENTS, CharacterClass, character_class
from .dao import (CHANGE_PRICE, ELEMENT_BY_KEY, ELEMENT_LEVEL, ELEMENTS, PATH_BY_KEY, PATH_DISCOUNT, PATH_LEVEL,
                  PATH_PRACTICE, PATHS, WEAK_ROOT_PRACTICE, HIGHER_BY_PAIR, HIGHER_DAOS, Element, HigherDao, Path,
                  merge_mods, roll_roots)
from .items import ITEM_BY_KEY, SLOTS, STARTING_KIT, STARTING_STACKS, Item, item as get_item
from .legends import LEGENDS
from .lineage import ANCESTRAL, BLOOD_BY_KEY, PEOPLE, STAGE_NAMES, STEPS, TECHNIQUE_BY_KEY, TECHNIQUES
from .races import RaceProfile, profile as race_profile
from .rules import ATTRIBUTES, DEFAULT_RULES, REALMS, Dice, Rules, clamp, stat_bonus
from .skills import CRAFT_SKILLS, FAMILIES, PERSONAL_SKILL_LEVEL, SKILL_BY_KEY, SKILLS
from .spells import SPELL_BY_KEY, SPELLBOOKS, Spell, families_of, spell as get_spell, spells_of
from .tiers import (EXPERT, GRANDMASTER, HIDE_AND_STRIKE, IN_COMBAT, LEGENDARY, MASTER, STEALTH_START, TIERS, Tier,
                    tier_for)

# realm that resists what a weapon or its ammunition inflicts
_CONDITION_REALM = {R.POISONED: "air", R.STONED: "earth", R.PARALYZED: "water", R.BLINDED: "fire",
                    R.AFRAID: "mental", R.INSANE: "mental", R.ASLEEP: "mental"}

# spells a new caster picks first, by spellbook
_FIRST_SPELLS = {
    "thaumaturgy": ("energy_blast", "sleep", "armor_shield", "chilling_touch"),
    "theology": ("heal_wounds", "bless", "make_wounds", "stamina"),
    "alchemy": ("heal_wounds", "acid_splash", "sleep", "poison"),
    "theosophy": ("mental_attack", "heal_wounds", "sleep", "bless"),
}
# spells without use in a fight that every party wants in a dungeon; the automatic choice picks them too
_EXPLORING_SPELLS = ("knock_knock", "divine_trap", "detect_secret", "levitate")
# successes a level usually brings in play, for characters that start out experienced (``rise_to``)
_PRACTICE = {"weapon": 45, "shield": 35, "spell": 35, "oratory": 45, "other": 6}


# how the casts of a level fall on the families, the favourite first
_FAMILY_SHARE = (0.45, 0.2, 0.15, 0.1, 0.05)

# what a Divine Mind Control and the Dao of the Mountain shrug off
_OF_THE_MIND = frozenset({R.ASLEEP, R.AFRAID, R.CHARMED, R.INSANE})
_OF_THE_BODY = frozenset({R.PARALYZED, R.SLOWED})


@dataclass
class LevelUp:
    level: int
    hp: int
    attributes: dict
    skill_points: int
    skills: dict
    spells: list
    grown: list = field(default_factory=list)      # names of the treasures of fate that took a new shape
    news: str = ""              # what else is new, of a spirit beast that has grown

    def text(self) -> str:
        parts = [f"level {self.level}", f"+{self.hp} hit points"]
        parts += [f"{R.ATTRIBUTE_NAMES[a]} +{v}" for a, v in self.attributes.items()]
        parts += [f"learned {SPELL_BY_KEY[s].name}" for s in self.spells]
        parts += [f"the {name} grows" for name in self.grown]
        return ", ".join(parts + [self.news] * bool(self.news))


def roll_bonus_points(rng: random.Random) -> int:
    """Bonus points at creation: usually 6 to 11, with luck a good deal more."""
    points = 5 + rng.randint(1, 6)
    while rng.random() < 0.12 and points < 30:
        points += 5
    return points


def starting_attributes(race: str, sex: str | None = None, rules: Rules = DEFAULT_RULES, blood: str | None = None) -> dict[str, int]:
    """What a new character of this race, blood and sex starts with, before any bonus point."""
    race, told = lineage.split(race)
    base = dict(race_profile(race).attributes)
    for a, v in lineage.blood_attributes(race, blood or told).items():
        base[a] += v
    if sex == "female" and rules.sex_modifiers:
        base["str"] -= 2
        base["per"] += 1
        base["kar"] = base.get("kar", 0) + 1
    return base


def points_needed(race: str, cls: str, sex: str | None = None, rules: Rules = DEFAULT_RULES, blood: str | None = None) -> int:
    """Bonus points a new character of this race (and sex) must spend to enter the class."""
    base = starting_attributes(race, sex, rules, blood)
    return sum(max(0, need - base[a]) for a, need in character_class(cls).requirements.items())


def eligible_classes(race: str, bonus: int, sex: str = "female", rules: Rules = DEFAULT_RULES, blood: str | None = None) -> list[str]:
    """The classes a new character of this race can enter with ``bonus`` points to spend."""
    return [c.key for c in CLASS_BY_KEY.values() if points_needed(race, c.key, sex, rules, blood) <= bonus
            and not (c.sex and rules.valkyrie_female_only and sex != c.sex)]


class Character(Actor):
    is_character = True
    is_beast = False                            # see ``beasts``
    party_of = DEFAULT_RULES.party_size         # members of the party, set by ``Party``: decides the slots of a pack

    def __init__(self, name: str, race: str, cls: str, sex: str = "female", rules: Rules = DEFAULT_RULES,
                 blood: str | None = None, element: str | None = None, technique: str | None = None):
        """``blood``: the bloodline of a Yao or half-Yao, also as "yao:fox" in ``race``. ``element``: which of the two
        elements of an ancestry is the strong root. ``technique``: how a human or a half trains the body at first."""
        self._init_actor()
        self.name = name
        self.race, told = lineage.split(race)
        race = self.race
        people = PEOPLE.get(race)
        self.old_people = people is None        # of a people from before the bloodlines
        self.blood: str | None = None           # ancestry or bloodline, see ``lineage``
        self.blood_stage = 0
        self.techniques: dict[str, int] = {}    # body technique -> depth 1..3
        self.body_steps = 1                     # steps of ``lineage.STEPS`` taken
        self.body_hp = 0                        # part of ``max_hp`` that a technique gave
        self.body_sp: dict[str, int] = {}
        self.cls_key = cls
        self.sex = sex
        self.rules = rules
        self.level = 1
        self.xp = 0
        if people is not None and people.blood:
            self.blood = people.blood if people.blood != "any" else blood or told \
                or lineage.fitting_blood(character_class(cls), py_rng("blood", name, race, cls, sex))
            if self.blood not in BLOOD_BY_KEY or people.blood == "any" and not BLOOD_BY_KEY[self.blood].is_bloodline:
                raise ValueError(f"unknown bloodline {self.blood!r}")
            self.blood_stage = people.start
        self.attributes = dict(starting_attributes(race, blood=self.blood), kar=10)
        self.skills: dict[str, int] = {}
        self.tiers: dict[str, int] = {}         # tier opened per skill, see ``tiers``; missing: the first
        self.branches: dict[str, str] = {}      # version chosen per skill, see ``branches``
        if people is None:                      # (strong, *weak); the strong one is "" for humans
            self.roots = roll_roots(py_rng("roots", name, race, cls, sex), race, self.attributes)
        else:
            self.roots = self._inborn_roots(element or py_rng("roots", name, race, cls, sex).choice(self.root_choices(self.blood)))
            if not self.blood or people.half:
                self.techniques = {technique or lineage.DEFAULT_TECHNIQUE.get(cls, "jade_bones"): 1}
        self.element: str | None = None         # the Dao, see ``dao``
        self.path: str | None = None
        self.insights: set[str] = set()         # trials passed, "legendary:sword"; opens the tiers above Grandmaster
        self.spells: set[str] = set()
        self.sp: dict[str, list[int]] = {r: [0, 0] for r in REALMS}
        self.equipment: dict[str, Item | None] = {s: None for s in SLOTS}
        self.inventory: list[Item] = []
        self.left: dict[str, int] = {}          # finds that nobody had room for, until the game puts them on the ground
        self.ammo: dict[str, int] = {}          # stackables by item key: ammunition and thrown weapons
        self.loaded: str | None = None          # key of the ammunition to shoot; None: whatever fits
        self.gold = 0
        self.skill_points = 0
        self.spell_picks = 0
        self.bonus_points = 0
        self.miss_chance = 100          # Wizardry's hidden to-hit statistic: lower is better
        self.highest_level = 1          # highest level ever reached, in any class
        self.past_classes: list[tuple[str, int]] = []
        self.max_hp = self.hp = 1
        self.max_stamina = self.stamina = 1
        self.kinds = frozenset({"humanoid", race})
        self._refresh()

    # ------------------------------------------------------------- definitions
    @property
    def cls(self) -> CharacterClass:
        return CLASS_BY_KEY[self.cls_key]

    @property
    def profile(self) -> RaceProfile:
        return race_profile(self.race, self.old_people)

    # ------------------------------------------------------- blood and body, see ``lineage``
    @staticmethod
    def root_choices(blood: str | None) -> tuple[str, ...]:
        """The elements one of which is the strong root of this blood."""
        return BLOOD_BY_KEY[blood].elements if blood else ("",)

    def _inborn_roots(self, element: str) -> tuple[str, ...]:
        if not self.blood:
            return ("",)
        b = BLOOD_BY_KEY[self.blood]
        if element not in b.elements:
            raise ValueError(f"{b.name} has no root in {element}")
        return (element, *b.opposed)

    @property
    def people(self) -> "lineage.People | None":
        return None if self.old_people else PEOPLE.get(self.race)

    @property
    def strong_root(self) -> str:
        """The element whose bonus is double, "" while the blood sleeps or without one."""
        return self.roots[0] if self.old_people or self.blood_stage else ""

    @property
    def closed_elements(self) -> tuple[str, ...]:
        """Elements a full dwarf, elf or Yao can never follow. The halves only learn slowly there."""
        p = self.people
        return self.roots[1:] if p is not None and p.blood and not p.half else ()

    @property
    def sight(self) -> str:
        return BLOOD_BY_KEY[self.blood].sight if self.blood and self.race != "human" else lineage.DAY

    def gift(self, key: str) -> int:
        return self.blood_stage if self.blood and BLOOD_BY_KEY[self.blood].gift == key else 0

    def body_mod(self, key: str) -> int:
        v = 0
        if self.blood:
            b = BLOOD_BY_KEY[self.blood]
            v = (b.mods[self.blood_stage - 1] if self.blood_stage else b.asleep).get(key, 0)
        for t, depth in self.techniques.items():
            v += TECHNIQUE_BY_KEY[t].mods[depth - 1].get(key, 0)
        return min(v, 100)

    def body_options(self) -> list[dict]:
        """What the next step of the body can be: the blood, or for humans a technique to deepen or to begin."""
        if self.old_people or self.body_steps >= len(STEPS):
            return []
        if self.blood and self.race != "human":
            b = BLOOD_BY_KEY[self.blood]
            return [{"key": "blood", "name": f"{b.name}: {STAGE_NAMES[self.blood_stage + 1]}", "text": lineage.stage_words(b, self.blood_stage + 1)}]
        return [{"key": t.key, "name": t.name + (f", depth {d + 1}" if (d := self.techniques.get(t.key, 0)) else ", new"),
                 "text": t.texts[d]} for t in TECHNIQUES if self.techniques.get(t.key, 0) < len(t.mods)]

    @property
    def body_price(self) -> int:
        return STEPS[self.body_steps][1] if self.body_options() else 0

    @property
    def _needs_blood_rites(self) -> bool:
        p = self.people
        return p is not None and bool(p.blood) and not p.half and lineage.ANCESTORS_MARK not in self.insights

    def body_obstacle(self, party=None, trainer: bool = False) -> str | None:
        """What keeps the next step of the body shut; None when it can be taken. ``party``: whose packs hold the essence."""
        if not self.body_options():
            return "the body is fully trained"
        level, price = STEPS[self.body_steps]
        if self.highest_level < level:
            return f"needs level {level}"
        if self.skill_points < price:
            return f"needs {price} points"
        if self._needs_blood_rites and not trainer:
            if self.blood_stage + 1 == ANCESTRAL:
                if lineage.ANCESTOR not in self.insights:
                    return "needs the trial of the ancestor"
            elif self._essence(party) is None:
                return f"needs {lineage.ESSENCE_PIECES} {ITEM_BY_KEY[GRADES[lineage.ESSENCE_GRADE - 1].essence].name} or better"
        return None

    @property
    def seeks_ancestor(self) -> bool:
        """Is the trial of the ancestor what is missing for the last step of the blood?"""
        return self._needs_blood_rites and self.blood_stage + 1 == ANCESTRAL and self.highest_level >= STEPS[-1][0] \
            and lineage.ANCESTOR not in self.insights

    def _essence(self, party=None) -> str | None:
        """The cheapest essence of which the party has enough."""
        who = list(party) if party is not None else [self]
        return next((g.essence for g in GRADES[lineage.ESSENCE_GRADE - 1:]
                     if sum(m.count(g.essence) for m in who) >= lineage.ESSENCE_PIECES), None)

    def train_body(self, key: str = "blood", party=None, trainer: bool = False) -> str:
        """Take the next step. Returns what it brought."""
        why = self.body_obstacle(party, trainer)
        if why:
            raise ValueError(why)
        option = next((o for o in self.body_options() if o["key"] == key), None)
        if option is None:
            raise ValueError(f"{self.name} cannot train that")
        if self._needs_blood_rites and not trainer and self.blood_stage + 1 < ANCESTRAL:
            essence, left = self._essence(party), lineage.ESSENCE_PIECES
            for m in [self] + [m for m in (party or ()) if m is not self]:
                left -= m.take(essence, left) if left else 0
        self.skill_points -= self.body_price
        self.body_steps += 1
        if key == "blood":
            self.blood_stage += 1
        else:
            self.techniques[key] = self.techniques.get(key, 0) + 1
        self._refresh()
        self._settle_body()
        return f"{option['name']}: {option['text']}"

    def wake_blood(self) -> None:
        """A gift of fate: the blood of a half is awake from birth and stays a stage ahead."""
        self.blood_stage = max(self.blood_stage, lineage.AWAKENED)
        self._refresh()
        self._settle_body()

    def take_in_blood(self, blood: str) -> str:
        """The treasure of a human: the blood of a great beast. Every Dao stays open."""
        b = BLOOD_BY_KEY[blood]
        if self.old_people or self.race != "human":
            raise ValueError(f"the blood of {self.name} accepts no other")
        if self.blood:
            raise ValueError(f"{self.name} carries the {BLOOD_BY_KEY[self.blood].name} bloodline already")
        if self.highest_level < lineage.TREASURE_LEVEL:
            raise ValueError(f"the blood would burn {self.name} before level {lineage.TREASURE_LEVEL}")
        self.blood, self.blood_stage, self.roots = blood, 1, (b.elements[0],)
        for a, v in {**{a: 1 for a in b.up}, **{a: -1 for a in b.down}}.items():
            self.attributes[a] = int(clamp(self.attributes[a] + v, 1, max(self.attributes[a], self.rules.attribute_cap)))
        self._refresh()
        return lineage.stage_words(b, 1)

    def _settle_body(self) -> None:
        """Bring the shares of hit points and mana that a technique adds up to date."""
        want = (self.max_hp - self.body_hp) * self.body_mod("hp") // 100
        self.max_hp += want - self.body_hp
        if self.alive:
            self.hp = max(1, min(self.max_hp, self.hp + want - self.body_hp))
        self.body_hp = want
        for realm, pool in self.sp.items():
            had = self.body_sp.get(realm, 0)
            more = (pool[1] - had) * self.body_mod("mana") // 100
            pool[0] = max(0, min(pool[1] + more - had, pool[0] + more - had))
            pool[1] += more - had
            self.body_sp[realm] = more

    def _refresh(self):
        self.abilities = frozenset(self.cls.abilities) | frozenset(self.profile.abilities) | ({"flying"} if self.gift("wings") else frozenset())
        self.max_stamina = 2 * self.attr("vit") + self.attr("str") + 3 * self.level
        self.stamina = min(self.stamina, self.max_stamina)

    def attr(self, key: str) -> int:
        v = self.attributes[key] + self.worn_mod(key) + self.dao_mod(key)
        if key in ("str", "dex", "spd"):
            v += 2 * self.strength(R.EMPOWERED) - 2 * self.strength(R.WEAKENED)
        return v

    def skill(self, key: str) -> int:
        return self.skills.get(key, 0)

    def regen(self) -> int:
        sap = self.gift("sap")
        return super().regen() + self.worn_mod("regen") + self.dao_mod("regen") + (1 + self.level // (12, 7, 4)[sap - 1] if sap else 0)

    def worn_mod(self, key: str) -> int:
        """Sum of a modifier (``str``, ``resist_fire``, ``regen``, ``ac`` ...) over everything worn."""
        total, runes = 0, []
        for it in self.equipment.values():
            if it and it.mods:
                total += sum(v for k, v in it.mods if k == key)
                runes += [v for k, v in it.rune if k == key]
        return total - sum(runes) + max(runes) if len(runes) > 1 else total       # of the same rune only the strongest counts

    # ------------------------------------------------------------------ armour
    @property
    def load(self) -> float:
        """Weight that is felt: what lies in a spatial bag does not count."""
        stacks = sum(ITEM_BY_KEY[k].weight * n for k, n in self.ammo.items())
        light = bags.space(self).light if any(i.kind == "bag" for i in self.inventory) else 0.0
        return self.worn_weight + sum(i.weight for i in self.inventory) + stacks - light

    @property
    def worn_weight(self) -> float:
        return sum(i.weight for i in self.equipment.values() if i and not i.stackable)

    @property
    def space(self) -> "bags.Space":
        """Slots of the pack and its bags, used and in all."""
        return bags.space(self)

    def room_for(self, it: "Item | str") -> int:
        """How many more pieces of a thing this character can take, by slots and by weight."""
        return bags.room_for(self, get_item(it) if isinstance(it, str) else it)

    @property
    def carrying_capacity(self) -> float:
        """Wizardry VI/VII: 9 pounds per point of strength, 4.5 per point of vitality; faeries a third less."""
        cap = self.attributes["str"] * 9 + self.attributes["vit"] * 4.5
        return round(cap * 2 / 3, 1) if "flying" in self.profile.abilities else cap

    @property
    def encumbrance(self) -> int:
        """Load in the steps of the manual: 0 below half the capacity, 1 from 50 %, 2 from 67 %,
        3 from 76 %, 4 from 91 %."""
        share = 100 * self.load / max(1.0, self.carrying_capacity)
        return sum(share >= t for t in (50, 67, 76, 91))

    @property
    def encumbrance_to_hit(self) -> int:
        return (0, -5, -10, -20, -30)[self.encumbrance]

    @property
    def encumbrance_ac(self) -> int:
        return (0, 0, 1, 2, 4)[self.encumbrance]

    def base_armor_class(self) -> int:
        ac = 10 - self.profile.natural_ac
        heavy = False
        for slot, it in self.equipment.items():
            if not it or it.kind == "weapon":
                continue
            bonus = it.ac + it.bonus
            if it.kind == "shield":
                bonus += self.skill("shield") // 34 + 2 * self.legend("shield")
            ac -= bonus
            heavy = heavy or it.armor in ("mail", "plate") or it.kind == "shield"
        ac -= stat_bonus(self.attr("dex")) + stat_bonus(self.attr("spd"))
        ac -= self.skill("reflexion") // 20 + 2 * self.legend("reflexion")
        if "ninja_ac" in self.abilities and not heavy:
            ac -= self.level // 3 + self.skill("ninjutsu") // 20
        return ac + self.encumbrance_ac + self.worn_mod("ac") - self.dao_mod("ac") - self.body_mod("ac")

    def base_resist(self, realm: str) -> int:
        r = self.profile.resist.get(realm, 0) + 2 * self.level + max(0, self.attr("kar") - 12)
        r += self.worn_mod("resist_" + realm) + self.worn_mod("resist_all") + self.dao_mod("resist_" + realm)
        r += self.body_mod("resist_" + realm) + self.body_mod("resist_all")
        if realm == "mental":
            r += self.skill("mind_control") // 4 + 25 * (self.legend("mind_control") > 0)
        return r

    def add_condition(self, cond: str, turns: int, strength: int = 1) -> bool:
        if cond in _OF_THE_MIND and self.legend("mind_control") > 1 or cond in _OF_THE_BODY and self.higher_dao == "mountain":
            return False
        if cond == R.DISEASED and self.body_mod("health"):
            return False
        if cond == R.POISONED and (tough := self.body_mod("poison")):
            if tough >= 100:
                return False
            turns = turns if turns == R.PERMANENT else max(1, round(turns * (100 - tough) / 100))
        return super().add_condition(cond, turns, strength)

    def initiative(self, rng, rules: Rules = DEFAULT_RULES) -> int:
        return super().initiative(rng, rules) - 3 * self.encumbrance + self.body_mod("initiative")

    # ----------------------------------------------------------------- attacks
    def to_hit_base(self, rules: Rules = DEFAULT_RULES) -> float:
        return rules.base_to_hit + rules.to_hit_per_miss_point * (100 - self.miss_chance) \
            + R.MODE_STEP * stat_bonus(self.attr("dex")) + self.encumbrance_to_hit

    def damage_bonus(self) -> int:
        s = self.attr("str")
        return stat_bonus(s) if s >= 15 else -1 if s < 6 else 0

    def _counts(self, skill: str, rules: Rules) -> tuple[int, int]:
        """Primary attacks (level and speed) and swings per attack (dexterity and level)."""
        attacks = 1 + (self.level + 2 * stat_bonus(self.attr("spd")) > self.cls.attack_rate)
        reach = self.attr("dex") + self.level // 2
        swings = 1 + (reach >= 18) + (reach >= 26)
        return min(attacks, rules.max_attacks), min(swings, rules.max_swings) + (self.legend(skill) > 0) + self.dao_mod("swings")

    def killing_blow(self, helpless: bool = False, hidden: bool = False) -> int:
        """Vital Strike: a fifth of a percent per point, 20 % at 100; the Shadow Assassin has 5 % more. Basic works
        only on helpless foes, Expert also out of hiding, Master on everyone."""
        tier = self.skill_tier("kirijutsu")
        if "critical" not in self.abilities or not (helpless or tier >= MASTER or (hidden and tier >= EXPERT)):
            return 0
        return self.skill("kirijutsu") // 5 + (5 if "ninja_crit" in self.abilities else 0) + self.dao_mod("crit")

    @property
    def stealth(self) -> int:
        """How far the character is on the Shadow Arts ladder (``tiers.IN_DARKNESS`` ...), -1 without it."""
        if "hide" not in self.abilities:
            return -1
        tier = self.skill_tier("ninjutsu")
        return min(HIDE_AND_STRIKE, max(tier, min(IN_COMBAT, tier + STEALTH_START.get(self.cls_key, 0))))

    def _weapon_profile(self, w: Item, rules: Rules, offhand=False) -> AttackProfile:
        skill = self.skill(w.skill)
        attacks, swings = self._counts(w.skill, rules)
        if offhand:     # secondary attacks need speed or experience and weapon skill (manual)
            attacks = min(rules.max_secondary, 1 + (attacks > 1 and skill >= 40) + ("four_arms" in self.abilities))
            swings = 1
        to_hit = w.to_hit + 5 * w.bonus + skill // 3 - (10 if offhand else 0)
        if w.reach >= R.THROWN:
            to_hit += self.skill("eagle_eye") // 5 + self.dao_mod("ranged") + 10 * (self.legend("eagle_eye") > 0)
        crit = w.crit
        plus = w.damage.bonus + w.bonus + self.damage_bonus()
        cond, chance, uses = w.condition, w.chance, None
        if w.ammo:
            shot = self.ammo_for(w)
            to_hit += shot.to_hit + 5 * shot.bonus
            plus += shot.damage.bonus + shot.bonus
            if shot.condition:
                cond, chance = shot.condition, shot.chance
            uses = shot.key
        elif w.stackable:
            uses = w.key
        dice = Dice(w.damage.n, w.damage.sides, plus)
        return AttackProfile(w.name, dice, w.modes[0], w.skill, to_hit, w.reach, attacks, swings, crit,
                             cond, chance, _CONDITION_REALM.get(cond), stamina=1 + (w.weight >= 8), offhand=offhand,
                             uses=uses)

    # ---------------------------------------------------------------- ammunition
    def ammo_for(self, weapon: Item | None = None) -> Item | None:
        """The ammunition the next shot of ``weapon`` (default: the one in hand) will use:
        the loaded kind while it lasts, else the first that fits. None when there is none."""
        weapon = weapon or self.equipment["weapon"]
        if weapon is None or not weapon.ammo:
            return None
        if self.loaded and self.ammo.get(self.loaded, 0) > 0 and ITEM_BY_KEY[self.loaded].ammo == weapon.ammo:
            return ITEM_BY_KEY[self.loaded]
        return next((ITEM_BY_KEY[k] for k, n in self.ammo.items()
                     if n > 0 and ITEM_BY_KEY[k].kind == "ammo" and ITEM_BY_KEY[k].ammo == weapon.ammo), None)

    def load_ammo(self, key: "str | Item | None") -> None:
        """Choose which ammunition to shoot (None: whatever fits the weapon)."""
        key = key.key if isinstance(key, Item) else key
        if key is not None and (self.ammo.get(key, 0) <= 0 or ITEM_BY_KEY[key].kind != "ammo"):
            raise ValueError(f"{self.name} carries no such ammunition")
        self.loaded = key

    def shots_left(self, weapon: Item | None = None) -> int | None:
        """Attacks the weapon in hand can still make; None for weapons that need no ammunition."""
        weapon = weapon or self.equipment["weapon"]
        if weapon is None:
            return None
        if weapon.ammo:
            return sum(n for k, n in self.ammo.items() if ITEM_BY_KEY[k].kind == "ammo" and ITEM_BY_KEY[k].ammo == weapon.ammo)
        return self.ammo.get(weapon.key, 0) if weapon.stackable else None

    def spend_shot(self, key: str) -> bool:
        """Use up one arrow, stone or thrown weapon. False when there was none left."""
        n = self.ammo.get(key, 0)
        if n <= 0:
            return False
        if n == 1:
            del self.ammo[key]
            for slot in ("weapon", "offhand"):       # the last thrown weapon has left the hand
                if self.equipment[slot] is not None and self.equipment[slot].key == key:
                    self.equipment[slot] = None
        else:
            self.ammo[key] = n - 1
        return True

    def _unarmed_profile(self, rules: Rules) -> AttackProfile:
        skill = self.skill("hands_feet")
        attacks, swings = self._counts("hands_feet", rules)
        if "unarmed" in self.abilities:
            dice = Dice(1 + self.level // 6, 4, 1 + self.level // 3 + self.damage_bonus())
        else:
            dice = Dice(1, 3, self.damage_bonus())
        if "natural_weapons" in self.abilities:
            dice = Dice(dice.n, dice.sides, dice.bonus + 2)
        if self.gift("claws"):
            dice = Dice(dice.n, dice.sides, dice.bonus + 2 + self.gift("claws") * self.level // 8)
        return AttackProfile("Hands & Feet", dice, "punch", "hands_feet", skill // 3, R.SHORT, attacks, swings)

    def attack_profiles(self, rules: Rules | None = None) -> list[AttackProfile]:
        rules = rules or self.rules
        w, off = self.equipment["weapon"], self.equipment["offhand"]
        if w and w.ammo and self.ammo_for(w) is None:
            w = None                                    # nothing to shoot: fists and feet
        out = [self._weapon_profile(w, rules) if w else self._unarmed_profile(rules)]
        if off and off.kind == "weapon":
            out.append(self._weapon_profile(off, rules, offhand=True))
        return out

    def weapon_modes(self) -> tuple[str, ...]:
        w = self.equipment["weapon"]
        if w and w.ammo and self.ammo_for(w) is None:
            w = None
        return w.modes if w else ("punch", "kick")

    # ------------------------------------------------------------------- magic
    @property
    def families(self) -> tuple[str, ...]:
        """The spell families the class can learn, as skills."""
        return tuple(f for f in FAMILIES if self.cls.may_learn(f))

    def mixes(self, spell: Spell) -> bool:
        return "alchemy" in spell.books and any("alchemy" in CLASS_BY_KEY[c].spellbooks
                                                for c in (self.cls_key, *(c for c, _ in self.past_classes)))

    def power_limit(self, spell: Spell) -> int:
        """Highest power level the caster may use (1..7), 0 when the spell is unknown.
        Wizardry VI/VII: a spell of level X at power Y needs character level X + Y - 1."""
        if spell.key not in self.spells:
            return 0
        return int(clamp(self.level - spell.level + 1, 1, self.rules.max_power))

    def family_level(self, family: str) -> int:
        """Highest spell level the skill in a family opens: 18 for level 2, then 36, 54, 72, 90, 98."""
        return sum(1 for t in self.rules.spell_level_thresholds if self.skill(family) >= t)

    def _open_level(self, family: str) -> int:
        """Spell level open in a family. A master of one family is not lost in the others: they lag behind the
        best one by ``Rules.family_lag`` levels at most, and the first spell of a family by one, so there is
        always something to practise with."""
        best = max((self.family_level(f) for f in self.families), default=0)
        entry = min((s.level for b in self.cls.spellbooks for s in spells_of(b) if s.family == family), default=8)
        return max(self.family_level(family), best - self.rules.family_lag, entry if entry < best else 0)

    def max_power(self, spell: Spell) -> int:
        return min(self.power_limit(spell), self.sp[spell.realm][0] // spell.cost)

    def castable(self) -> list[Spell]:
        return [SPELL_BY_KEY[k] for k in sorted(self.spells) if self.sp[SPELL_BY_KEY[k].realm][0] >= SPELL_BY_KEY[k].cost]

    def spell_points(self, realm: str) -> int:
        return self.sp[realm][0]

    def pay(self, spell: Spell, power: int) -> None:
        self.sp[spell.realm][0] = max(0, self.sp[spell.realm][0] - spell.cost * power)

    def restore_spell_points(self, amount: int) -> int:
        """Give back up to ``amount`` spell points in every realm. Returns the total restored."""
        total = 0
        for pool in self.sp.values():
            n = max(0, min(int(amount), pool[1] - pool[0]))
            pool[0] += n
            total += n
        return total

    def learnable_spells(self) -> list[Spell]:
        """Spells of the class's books that skill (and, for hybrids, level) allow and that are not known."""
        top = self.cls.spell_level(self.level)
        out = {}
        level = {f: min(top, self._open_level(f)) for f in self.families}
        for book in self.cls.spellbooks:
            for s in spells_of(book, top):
                if s.key not in self.spells and s.level <= level[s.family]:
                    out[s.key] = s
        return sorted(out.values(), key=lambda s: (s.level, s.name))

    def learn_spell(self, key: str, force: bool = False) -> Spell:
        s = get_spell(key)
        if not force and s.key not in {x.key for x in self.learnable_spells()}:
            raise ValueError(f"{self.name} ({self.cls.name}, level {self.level}) cannot learn {s.name} yet")
        if not force:
            if self.spell_picks < 1:
                raise ValueError(f"{self.name} has no spell to choose right now")
            self.spell_picks -= 1
        first_in_realm = not any(SPELL_BY_KEY[k].realm == s.realm for k in self.spells)
        self.spells.add(s.key)
        if first_in_realm:
            gain = s.cost + 2 + self._casting_bonus()
            self.sp[s.realm][0] += gain
            self.sp[s.realm][1] += gain
        return s

    def _casting_bonus(self) -> int:
        return stat_bonus(self.attributes["pie"])         # piety of 15 and more brings extra spell points

    def _grow_spell_points(self, rng) -> None:
        known = {}
        for k in sorted(self.spells):          # a set: without an order the dice would fall differently each run
            known[SPELL_BY_KEY[k].realm] = known.get(SPELL_BY_KEY[k].realm, 0) + 1
        for realm, n in known.items():
            gain = rng.randint(1, 3) + n + self._casting_bonus()
            self.sp[realm][0] += gain
            self.sp[realm][1] += gain

    # ------------------------------------------------------------------ skills
    def may_learn(self, skill: str) -> bool:
        s = SKILL_BY_KEY[skill]
        if s.category == "personal" and self.level < PERSONAL_SKILL_LEVEL:
            return False
        return self.cls.may_learn(skill)

    def train(self, skill: str, points: int = 1) -> int:
        """Study: spend level-up points on a skill, up to the cap of its tier. Returns the points spent."""
        if not self.may_learn(skill):
            raise ValueError(f"{an(self.cls.name)} of level {self.level} cannot study {SKILL_BY_KEY[skill].name}")
        if not SKILL_BY_KEY[skill].by_study:
            raise ValueError(f"{SKILL_BY_KEY[skill].name} grows by use, not by study")
        each = self.rules.study_per_point
        room = self.skill_ceiling(skill) - self.skill(skill)
        points = min(points, self.skill_points, -(-room // each))
        if points > 0:
            self.skills[skill] = self.skill(skill) + min(room, points * each)
            self.skill_points -= points
        return max(0, points)

    # ------------------------------------------------------------------- tiers
    def skill_tier(self, skill: str) -> int:
        """Index into ``TIERS``. A value from before there were tiers keeps the tier it needs."""
        return max(self.tiers.get(skill, 0), tier_for(self.skill(skill)))

    def skill_ceiling(self, skill: str) -> int:
        """How far the skill can grow before the next tier has to be opened."""
        return min(self.rules.skill_cap, TIERS[self.skill_tier(skill)].cap)

    def next_tier(self, skill: str) -> Tier | None:
        i = self.skill_tier(skill) + 1
        return TIERS[i] if i < len(TIERS) and (i <= GRANDMASTER or skill in LEGENDS) else None

    def tier_obstacle(self, skill: str, trainer: bool = False) -> str | None:
        """What still keeps the next tier shut, as a short text; None when it can be opened now.
        ``trainer``: a master of the skill is at hand."""
        t = self.next_tier(skill)
        if t is None:
            return "the highest tier is open"
        if not self.may_learn(skill):
            return f"{an(self.cls.name)} cannot learn it"
        if t.insight and not self.on_path(skill):
            return "not on this path"
        if self.skill(skill) < self.skill_ceiling(skill):
            return f"needs skill {self.skill_ceiling(skill)}"
        if self.highest_level < t.level:
            return f"needs level {t.level}"
        if self.skill_points < self.tier_price(skill):
            return f"needs {self.tier_price(skill)} points"
        if t.trainer and not trainer:
            return "needs a trainer"
        if t.insight and f"{t.key}:{skill}" not in self.insights:
            return "needs a trial"
        return None

    def trial_open(self, skill: str) -> Tier | None:
        """The tier above Grandmaster whose trial the character is ready for (points can still be missing)."""
        t = self.next_tier(skill)
        if t is None or not t.insight or not self.on_path(skill) or f"{t.key}:{skill}" in self.insights \
                or self.skill(skill) < self.skill_ceiling(skill) or self.highest_level < t.level:
            return None
        return t

    def legend(self, skill: str) -> int:
        return max(0, self.tiers.get(skill, 0) - GRANDMASTER)

    def open_tier(self, skill: str, trainer: bool = False) -> Tier:
        """Pay the points for the next tier of a full skill. The master's gold is the trainer's business."""
        why = self.tier_obstacle(skill, trainer)
        if why:
            raise ValueError(f"{SKILL_BY_KEY[skill].name}: {why}")
        t = self.next_tier(skill)
        self.skill_points -= self.tier_price(skill)
        self.tiers[skill] = self.skill_tier(skill) + 1
        return t

    def tier_price(self, skill: str) -> int:
        """Level-up points for the next tier: spell families and crafts cost half, skills of the character's path a fifth less."""
        t = self.next_tier(skill)
        if t is None:
            return 0
        return math.ceil(t.price * (self.rules.family_price if skill in FAMILIES or skill in CRAFT_SKILLS else 1)
                         * (PATH_DISCOUNT if self.on_path(skill) else 1) - 1e-9)

    # --------------------------------------------------------------------- dao
    def on_path(self, skill: str) -> bool:
        return self.path is not None and skill in PATH_BY_KEY[self.path].skills

    def dao_mod(self, key: str) -> int:
        if self.element is None:
            return 0
        v = ELEMENT_BY_KEY[self.element].mods.get(key, 0) * (1 + (self.element == self.strong_root)
            + any(it is not None and it.dao == self.element for it in self.equipment.values()))
        h = self._higher()
        return v + h.mods[key] if h and key in h.mods and self.higher_dao else v

    @property
    def dao_strike(self) -> tuple:
        h = self._higher()
        return h.strike if h and h.strike[0] and self.higher_dao else (None, 0)

    def _higher(self) -> HigherDao | None:
        return HIGHER_BY_PAIR.get((self.element, self.path))

    def higher_options(self, element: str) -> list[HigherDao]:
        """What an element can grow into, with the path already chosen or one that suits the class: skills that
        everybody can study do not count."""
        paths = {self.path} if self.path else {p.key for p in PATHS if set(p.skills) & set(self.cls.skills)}
        return [h for h in HIGHER_DAOS if h.element == element and h.path in paths]

    @property
    def higher_dao(self) -> str | None:
        """Element and path become one with the first Legendary skill of the path, if the pair fits."""
        h = self._higher()
        return h.key if h and any(self.legend(s) for s in PATH_BY_KEY[self.path].skills) else None

    @property
    def wound(self) -> str:
        return ELEMENT_BY_KEY[self.element].wound if self.element else R.WEAKENED

    def element_options(self) -> tuple[Element, ...]:
        """Elements open to the character: all that the blood does not close at first, later all but the opposed one."""
        if self.highest_level < ELEMENT_LEVEL:
            return ()
        shut = self.closed_elements
        if self.element is not None:
            shut += (self.element, ELEMENT_BY_KEY[self.element].opposed)
        return tuple(e for e in ELEMENTS if e.key not in shut)

    def choose_element(self, key: str) -> Element:
        """The first choice is free, turning to another element costs ``CHANGE_PRICE`` skill points."""
        e = ELEMENT_BY_KEY[key]
        self._turn(e, self.element, self.element_options())
        self.element = key
        self._refresh()
        return e

    def path_options(self) -> tuple[Path, ...]:
        """Paths open to the character: those with a skill the class can learn, later only compatible ones."""
        if self.highest_level < PATH_LEVEL or self.element is None:
            return ()
        fit = [p for p in PATHS if any(self.cls.may_learn(s) for s in p.skills)]
        return tuple(p for p in fit if self.path is None or p.key in PATH_BY_KEY[self.path].compatible)

    def choose_path(self, key: str) -> Path:
        """Tiers already reached stay after a change, but only skills of the new path can pass Grandmaster."""
        p = PATH_BY_KEY[key]
        self._turn(p, self.path, self.path_options())
        self.path = key
        return p

    def _turn(self, to, now: str | None, options: tuple) -> None:
        if to not in options:
            raise ValueError(f"the Dao of {to.name} is not open to {self.name}")
        if now is not None:
            if self.skill_points < CHANGE_PRICE:
                raise ValueError(f"turning to the Dao of {to.name} costs {CHANGE_PRICE} skill points")
            self.skill_points -= CHANGE_PRICE

    def branch_options(self, skill: str) -> tuple[Branch, ...]:
        """The versions of a skill still to choose from: two at Master, none before or after the choice."""
        if skill in self.branches or self.skill_tier(skill) < MASTER or not self.may_learn(skill):
            return ()
        return branches_of(skill)

    def choose_branch(self, key: str) -> Branch:
        b = BRANCH_BY_KEY[key]
        if b not in self.branch_options(b.skill):
            raise ValueError(f"{b.name} is not open to {self.name}")
        self.branches[b.skill] = key
        return b

    def branch(self, skill: str) -> str | None:
        return self.branches.get(skill)

    def spell_mods(self, spell: Spell) -> dict:
        mods = BRANCH_BY_KEY[self.branches[spell.family]].mods if spell.family in self.branches else {}
        h = self._higher()
        mods = merge_mods(mods, h.spell_mods) if h and spell.family in h.families and self.higher_dao else mods
        grace = self.gift("grace")
        if grace:
            mods = merge_mods(mods, {"heal": (1.15, 1.25, 1.4)[grace - 1]})
        breath = self.gift("breathing")
        return merge_mods(mods, {"damage": (1.1, 1.2, 1.33)[breath - 1]}) if breath and spell.kind in ("damage", "drain") else mods

    def use_skill(self, key: str, rng, rules: Rules | None = None, lessons: int = 1) -> bool:
        """Practice: skills that grow by use may improve by one per lesson. True if one did."""
        rules = rules or self.rules
        s = SKILL_BY_KEY.get(key)
        if not s or not s.by_use or not self.cls.may_learn(key):
            return False
        improved = False
        pace = (PATH_PRACTICE if self.on_path(key) else 1) * (WEAK_ROOT_PRACTICE if self.element in self.roots[1:] else 1)
        gift = max(self.attributes["int"], self.attributes["pie"]) if key in FAMILIES else self.attributes[s.attribute]
        for _ in range(lessons):
            cur = self.skill(key)
            chance = ((rules.skill_cap - cur) / rules.skill_gain_divisor + (gift - 10)) * pace
            if cur < min(rules.skill_cap, self.skill_ceiling(key)) and rng.random() * 100 < chance:
                self.skills[key] = cur + 1
                improved = True
        return improved

    def skill_check(self, skill: str, rng, difficulty: int = 50) -> bool:
        s = SKILL_BY_KEY[skill]
        chance = clamp(self.skill(skill) + 3 * self.attr(s.attribute) + self.level - difficulty, 2, 98)
        ok = rng.randint(1, 100) <= chance
        if ok:
            self.use_skill(skill, rng, lessons=self.rules.lessons_exploring)
        return ok

    def _auto_train(self, rng, trainer: bool = False) -> dict:
        """Spend the points as a sensible player would: open tiers first, save for the next one, study the rest."""
        before = dict(self.skills)
        w = self.equipment["weapon"]
        mine = [s for s in self.cls.primary if s in SKILL_BY_KEY and self.may_learn(s)]
        full = self.cls.spell_start == 1                   # hybrids keep to their two best families
        mine += [s for s in ((w.skill if w else "hands_feet"), *self._best_families(3 if full else 2))
                 if s not in mine and self.may_learn(s)]
        mine += [s for s in (("oratory",) if self.cls.spell_start == 1 and self.cls.spellbooks else ())
                 + (("shield",) if self.skill("shield") >= TIERS[0].cap else ()) if s not in mine and self.may_learn(s)]
        if self.element is None and self.element_options():
            self.choose_element(self.roots[0] or roll_roots(rng, "", self.attributes)[0])
        if trainer and self.path is None and self.path_options():      # needs a temple, so not in the middle of a fight
            calling = next(s for s in self.cls.primary if s in SKILL_BY_KEY)
            self.choose_path(max(self.path_options(), key=lambda p: (
                calling in p.skills, sum(s in self.cls.skills and s in FAMILIES for s in p.skills),
                sum(self.skill(s) for s in p.skills))).key)
        if trainer and self.path is not None:
            self.insights |= {f"{t.key}:{s}" for t in TIERS[LEGENDARY:] if self.highest_level >= t.level
                              for s in PATH_BY_KEY[self.path].skills}
        others = [s.key for s in SKILLS if s.by_study and self.may_learn(s.key) and s.key not in mine
                  and s.key not in CRAFT_SKILLS]             # crafts are for the player to choose
        while True:
            while self.body_obstacle(trainer=trainer) is None:
                options = {o["key"]: o for o in self.body_options()}
                own = [t for t in self.techniques if t in options]
                self.train_body("blood" if "blood" in options else own[0] if own else rng.choice(sorted(options)), trainer=trainer)
            for s in mine:
                while self.tier_obstacle(s, trainer) is None:
                    self.open_tier(s, trainer)
                if self.branch_options(s):
                    self.choose_branch(rng.choice(self.branch_options(s)).key)
            # keep the price of the gate the character will stand at soon
            soon = [self.tier_price(s) for s in mine if (t := self.next_tier(s)) and (not t.insight or self.on_path(s)) and self.highest_level >= t.level - 1
                    and self.skill(s) >= self.skill_ceiling(s) - 6]
            if self.body_options() and self.highest_level >= STEPS[self.body_steps][0] - 1 and (trainer or not self._needs_blood_rites or not self.seeks_ancestor):
                soon.append(self.body_price)
            if self.skill_points <= min(soon, default=0):
                break
            pools = [[s for s in p if SKILL_BY_KEY[s].by_study and self.skill(s) < self.skill_ceiling(s)] for p in (mine, others)]
            pool = pools[0] if pools[0] and (rng.random() < 0.7 or not pools[1]) else pools[1]
            if not pool:
                break
            self.train(rng.choice(pool), 1)
        return {k: v - before.get(k, 0) for k, v in self.skills.items() if v != before.get(k, 0)}

    def _best_families(self, n: int = 6) -> list[str]:
        """The families the character knows spells of, those of the calling first, then the most practised."""
        known = {SPELL_BY_KEY[k].family for k in self.spells}
        return sorted((f for f in self.families if f in known), key=lambda f: (f not in self.cls.primary, -self.skill(f)))[:n]

    def _seasoned(self, rng) -> None:
        """The practice a level brings, for a character whose fights nobody played."""
        w, off = self.equipment["weapon"], self.equipment["offhand"]
        self.use_skill(w.skill if w else "hands_feet", rng, lessons=_PRACTICE["weapon"])
        if off is not None and off.kind == "shield":
            self.use_skill("shield", rng, lessons=_PRACTICE["shield"])
        full = self.cls.spell_start == 1                   # hybrids cast now and then
        ranked = self._best_families() if self.spells else []
        for i, f in enumerate(ranked):
            share = _FAMILY_SHARE[min(i, len(_FAMILY_SHARE) - 1)]
            self.use_skill(f, rng, lessons=round(_PRACTICE["spell"] * share * self.rules.lessons_spell / (1 if full else 4)))
        if ranked:
            self.use_skill("oratory", rng, lessons=_PRACTICE["oratory"] // (1 if full else 4))
        for s in self.cls.primary:
            if s in SKILL_BY_KEY and SKILL_BY_KEY[s].category == "physical":
                self.use_skill(s, rng, lessons=_PRACTICE["other"])

    def rise_to(self, level: int, rng=None) -> list[LevelUp]:
        """An experienced character: the levels up to ``level`` with the practice and lessons they usually bring.
        ``gain_xp`` alone gives the levels but no practice, since that comes from fighting."""
        rng = rng or py_rng("rise", self.name, self.race, self.cls_key, level)
        ups = []
        while self.level < min(level, self.rules.max_level):
            self._seasoned(rng)
            self.xp = max(self.xp, self.xp_next)
            ups.append(self.level_up(rng, trainer=True))
        return ups

    # ------------------------------------------------------------------ levels
    def _hp_gain(self, rng, first=False) -> int:
        """Hit points of a level: the class's dice plus the vitality bonus (15 and more)."""
        vit = self.attributes["vit"]
        bonus = stat_bonus(vit) if vit >= 15 else -1 if vit < 8 else 0
        dice = Dice.parse(self.cls.hp_start if first else self.cls.hp_level)
        return max(1, dice.roll(rng) + bonus)

    def _lower_miss_chance(self, rng) -> int:
        if self.level > self.rules.to_hit_level_cap:
            return 0
        drop = min(self.miss_chance, Dice.parse(self.cls.miss_die).roll(rng))
        self.miss_chance -= drop
        return drop

    @property
    def xp_next(self) -> int:
        return self.cls.xp_for_level(self.level + 1, self.rules)

    def gain_xp(self, amount: int, rng=None, auto: bool = True) -> list[LevelUp]:
        """Add experience. With ``auto`` the character levels up at once."""
        self.xp += max(0, int(amount))
        ups = []
        while auto and self.alive and self.level < self.rules.max_level and self.xp >= self.xp_next:
            ups.append(self.level_up(rng))
        return ups

    @property
    def can_level_up(self) -> bool:
        return self.level < self.rules.max_level and self.xp >= self.xp_next

    def level_up(self, rng=None, spells: list[str] | None = None, auto_train: bool = True,
                 auto_spells: bool = True, trainer: bool = False) -> LevelUp:
        """One level: hit points, attributes, skill points, new spells, spell points.

        For a level-up screen pass ``auto_train=False, auto_spells=False``: the character
        then holds ``skill_points`` to spend with ``train`` and ``spell_picks`` to spend
        with ``learn_spell`` (choices in ``learnable_spells()``)."""
        rng = rng or py_rng("levelup", self.name, self.race, self.cls_key, self.level, self.xp)
        self.level += 1
        if self.level > self.highest_level:
            # new ground: full hit points, and the miss chance improves
            self.highest_level = self.level
            hp = self._hp_gain(rng)
            self._lower_miss_chance(rng)
        else:
            hp = 1          # levels regained after a change of profession bring one hit point each
        self.max_hp += hp
        self.hp += hp
        # one attribute rises; a coin decides whether another one does too, and so on. Never karma.
        gains = {}
        cap = self.rules.attribute_cap
        while True:
            open_ = [a for a in ATTRIBUTES[:-1] if self.attributes[a] < cap and a not in gains]
            if not open_:
                break
            gains[rng.choice(open_)] = 1
            if rng.random() < 0.5:
                break
        for a, v in gains.items():
            self.attributes[a] += v
        points = 4 + rng.randint(1, 6) + (self.people.lesson if self.people else 0)
        self.skill_points += points
        trained = self._auto_train(rng, trainer) if auto_train else {}
        learned = []
        picks = list(spells or [])
        options = self.learnable_spells()
        n = min(len(options), 1 + (self.cls.spell_start == 1 and rng.random() < 0.35)) if options else 0
        self.spell_picks += max(n, len(picks))
        if not picks and options and auto_spells:
            combat = [s for s in options if s.combat] or options
            helpful = [s for s in options if s.key in _EXPLORING_SPELLS]
            known = [SPELL_BY_KEY[k] for k in self.spells]
            if helpful and sum(s.combat for s in known) > 3 * sum(not s.combat for s in known):
                picks.append(min(helpful, key=lambda s: (s.level, _EXPLORING_SPELLS.index(s.key))).key)
            for _ in range(n - len(picks)):
                combat = [s for s in combat if s.key not in picks]
                if not combat:
                    break
                # half of the time the best there is, otherwise what was left behind
                lowest, top = min(s.level for s in combat), max(s.level for s in combat)
                strong = rng.random() < 0.5
                pick = rng.choice([s for s in combat if (s.level == top if strong else s.level <= lowest + 1)])
                picks.append(pick.key)
                combat.remove(pick)
        for key in picks:
            learned.append(self.learn_spell(key).key)
        self._grow_spell_points(rng)
        self._refresh()
        self._settle_body()
        self.stamina = self.max_stamina
        return LevelUp(self.level, hp, gains, points, trained, learned, treasures.grow(self))

    def meets(self, cls: str) -> bool:
        c = character_class(cls)
        if c.sex and self.rules_sex_locked and self.sex != c.sex:
            return False
        return all(self.attributes[a] >= v for a, v in c.requirements.items())

    @property
    def rules_sex_locked(self) -> bool:
        return self.rules.valkyrie_female_only

    def adopt_families(self) -> None:
        """For characters from before there were spell families: what they knew of a spellbook, tier and insight
        included, counts for every family in it. The version is theirs to choose again."""
        for book in SPELLBOOKS:
            value, tier = self.skills.pop(book, None), self.tiers.pop(book, 0)
            self.branches.pop(book, None)
            seen = {i for i in self.insights if i.endswith(f":{book}")}
            self.insights -= seen
            for f in families_of(book) if value is not None else ():
                self.skills[f] = max(self.skill(f), value)
                self.tiers[f] = max(self.tiers.get(f, 0), tier)
                self.insights |= {f"{i.split(':')[0]}:{f}" for i in seen}

    def change_class(self, cls: str) -> None:
        """Wizardry's profession change: back to level 1 with the new class's minimum
        attributes, keeping hit points, skills, spells and spell points."""
        new = character_class(cls)
        if cls == self.cls_key:
            raise ValueError("already of that class")
        if not self.meets(cls):
            raise ValueError(f"{self.name} does not meet the requirements of the {new.name}")
        self.past_classes.append((self.cls_key, self.level))
        self.highest_level = max(self.highest_level, self.level)
        base = self.profile.attributes if self.old_people else starting_attributes(self.race, blood=self.blood if self.race != "human" else None)
        for a in ATTRIBUTES[:-1]:
            self.attributes[a] = max(base[a], new.requirements.get(a, 0))
        self.cls_key = cls
        self.level, self.xp = 1, 0
        for family in self.families:
            self.skills.setdefault(family, 1)
        for slot, it in list(self.equipment.items()):
            if it and not it.usable_by(new, self):
                self.inventory.append(it)
                self.equipment[slot] = None
        self._refresh()

    # --------------------------------------------------------------- equipment
    def can_use(self, it: Item) -> bool:
        return it.usable_by(self.cls, self)

    def equip(self, it: "Item | str", slot: str | None = None) -> None:
        if isinstance(it, str):
            it = get_item(it)
        if it.slot is None:
            raise ValueError(f"{it.name} cannot be worn or wielded")
        if not self.can_use(it):
            raise ValueError(f"{an(self.profile.name[:-1] if self.profile.name.endswith('s') else self.profile.name)} "
                             f"{self.cls.name} cannot use {it.name}")
        if it.stackable and self.ammo.get(it.key, 0) <= 0:
            raise ValueError(f"{self.name} carries no {it.name}")
        if slot is None and it.slot == "accessory" and self.equipment["accessory"] is not None \
                and self.equipment["accessory2"] is None:
            slot = "accessory2"
        slot = slot or it.slot
        if slot == "offhand" and it.kind == "weapon" and it.hands != 1:
            raise ValueError("only a one-handed weapon fits the off hand")
        fits = (it.slot, "offhand") + (("accessory2",) if it.slot == "accessory" else ())
        if slot not in fits or (slot == "offhand" and it.kind not in ("weapon", "shield")):
            raise ValueError(f"{it.name} does not go into the {slot} slot")
        held = [self.equipment[slot]] + ([self.equipment["offhand"]] if slot == "weapon" and it.hands == 2 else [])
        stuck = next((h for h in held if h is not None and h.cursed), None)
        if stuck is not None:
            raise ValueError(f"the {stuck.name} is cursed and will not come off")
        main = self.equipment["weapon"]
        if slot == "offhand" and main and main.hands == 2:
            raise ValueError(f"{main.name} needs both hands")
        if it in self.inventory:
            self.inventory.remove(it)
        self.unequip(slot)
        if slot == "weapon" and it.hands == 2:
            self.unequip("offhand")
        self.equipment[slot] = it

    def unequip(self, slot: str, force: bool = False) -> Item | None:
        """Take off what is in ``slot``. A cursed item stays on (ValueError) unless ``force``."""
        it = self.equipment.get(slot)
        if it:
            if it.cursed and not force:
                raise ValueError(f"the {it.name} is cursed and will not come off")
            if not it.stackable:
                self.inventory.append(it)
            self.equipment[slot] = None
        return it

    def remove_curse(self) -> list[Item]:
        """Lift the curses: every cursed item worn crumbles. Returns what was destroyed."""
        gone = []
        for slot, it in self.equipment.items():
            if it is not None and it.cursed:
                self.equipment[slot] = None
                gone.append(it)
        return gone

    @property
    def cursed_items(self) -> list[Item]:
        return [it for it in self.equipment.values() if it is not None and it.cursed]

    def give(self, it: "Item | str", count: int = 1) -> Item:
        """Put ``count`` pieces into the pack. Ammunition and thrown weapons add to their stack.
        Whether they fit is for the caller to ask first (``room_for``)."""
        it = get_item(it) if isinstance(it, str) else it
        if count < 1:
            raise ValueError("count must be at least 1")
        if it.stackable:
            self.ammo[it.key] = self.ammo.get(it.key, 0) + count
        else:
            self.inventory.extend([it] * count)
        return it

    def count(self, it: "Item | str") -> int:
        """Pieces carried and not worn (for stackables: the whole stack, in hand or not)."""
        key = it.key if isinstance(it, Item) else it
        if key in self.ammo:
            return self.ammo[key]
        return sum(1 for i in self.inventory if i.key == key)

    def take(self, it: "Item | str", count: int = 1) -> int:
        """Remove up to ``count`` pieces from the pack (to sell, drop or hand over).
        Returns how many were removed. Worn items must be taken off first."""
        key = it.key if isinstance(it, Item) else it
        if key in self.ammo:
            n = min(count, self.ammo[key])
            self.ammo[key] -= n
            if self.ammo[key] <= 0:
                del self.ammo[key]
                if self.loaded == key:
                    self.loaded = None
                for slot in ("weapon", "offhand"):
                    if self.equipment[slot] is not None and self.equipment[slot].key == key:
                        self.equipment[slot] = None
            return n
        n = 0
        while n < count:
            found = next((i for i in self.inventory if i.key == key), None)
            if found is None:
                break
            self.inventory.remove(found)
            n += 1
        return n

    def stacks(self) -> list[tuple[Item, int]]:
        """Ammunition and thrown weapons carried, with their counts."""
        return [(ITEM_BY_KEY[k], n) for k, n in self.ammo.items() if n > 0]

    def _space_row(self) -> dict:
        s = self.space
        return {"used": s.used, "slots": s.slots, "bags": [b.key for b in bags.worn(self)], "bags_most": bags.BAGS_WORN,
                "special": [{"sort": k, "name": bags.SORTS[k], "used": n, "slots": of} for k, n, of in s.special]}

    def _item_row(self, it: Item, slot: str | None, count: int) -> dict:
        return {"key": it.key, "name": it.name, "kind": it.kind, "slot": slot or it.slot, "weight": it.weight,
                "equipped": slot is not None, "description": it.description, "count": count, "value": it.value,
                "level": it.level, "bonus": it.bonus, "magical": it.magical, "cursed": it.cursed,
                "usable": it.usable, "use_target": it.use_target, "can_use": self.can_use(it),
                "loaded": it.key == self.loaded}

    def ammo_status(self) -> dict | None:
        """What the weapon in hand shoots or throws and how much is left; None for other weapons."""
        w = self.equipment["weapon"]
        if w is None or not (w.ammo or w.stackable):
            return None
        shot = self.ammo_for(w) if w.ammo else w
        return {"weapon": w.key, "family": w.ammo, "key": shot.key if shot else None,
                "name": shot.name if shot else None, "count": self.ammo.get(shot.key, 0) if shot else 0,
                "total": self.shots_left(w) or 0,
                "choices": [{"key": i.key, "name": i.name, "count": n} for i, n in self.stacks()
                            if w.ammo and i.kind == "ammo" and i.ammo == w.ammo]}

    # -------------------------------------------------------------------- rest
    def rest(self) -> None:
        """A night's sleep: stamina and spell points return, wounds partly close."""
        if not self.alive:
            return
        for c in (R.ASLEEP, R.AFRAID, R.NAUSEATED, R.IRRITATED, R.BLINDED, R.SILENCED, R.SLOWED, R.WEAKENED,
                  R.HASTED, R.BLESSED, R.HIDDEN, R.DEFENDING, R.CHARMED):
            self.conditions.pop(c, None)
        for c in [c for c in self.conditions if c.startswith("ward:") or c in ("armored", "armormelt", "antimagic",
                                                                                "missile_shield", "berserk", "beast_shape", "reborn", "stone_shape")]:
            del self.conditions[c]
        self.stamina = self.max_stamina
        if not (self.has(R.POISONED) or self.has(R.DISEASED)):
            self.heal(max(1, self.max_hp // 4 + self.attributes["vit"] // 3))
        for realm in REALMS:
            self.sp[realm][0] = self.sp[realm][1]

    def revive(self, hp: int = 1) -> None:
        self.conditions.pop(R.DEAD, None)
        self.hp = clamp(hp, 1, self.max_hp)
        self.attributes["vit"] = max(1, self.attributes["vit"] - 1)   # Wizardry: each death costs vitality

    def die(self):
        super().die()

    # ------------------------------------------------------------------ export
    def _tier_row(self, key: str) -> dict:
        t = self.next_tier(key)
        return {"tier": TIERS[self.skill_tier(key)].name, "cap": self.skill_ceiling(key),
                "by_study": SKILL_BY_KEY[key].by_study, "next_tier": t.name if t else None,
                "legend": LEGENDS[key][self.skill_tier(key) - GRANDMASTER] if t and t.insight else None,
                "next_price": self.tier_price(key), "obstacle": self.tier_obstacle(key),
                "branch": BRANCH_BY_KEY[self.branches[key]].name if key in self.branches else None,
                "branch_options": [{"key": b.key, "name": b.name, "text": b.text} for b in self.branch_options(key)]}

    def sheet(self) -> dict:
        """The character as plain data, for a user interface or JSON."""
        return {
            "name": self.name, "race": self.race, "race_name": self.profile.name, "class": self.cls_key,
            "class_name": self.cls.name, "sex": self.sex, "level": self.level,
            "xp": self.xp, "xp_next": self.xp_next,
            "hp": self.hp, "hp_max": self.max_hp, "stamina": self.stamina, "stamina_max": self.max_stamina,
            "armor_class": self.armor_class(), "gold": self.gold, "miss_chance": self.miss_chance,
            "load": round(self.load, 1), "carrying_capacity": self.carrying_capacity, "space": self._space_row(),
            "attributes": dict(self.attributes),
            "resist": {r: self.resist(r) for r in REALMS},
            "spell_points": {r: list(v) for r, v in self.sp.items()},
            "skills": [{"key": s.key, "name": s.name, "category": s.category, "value": self.skill(s.key), **self._tier_row(s.key)}
                       for s in SKILLS if self.skill(s.key) > 0 or self.cls.may_learn(s.key)],
            "skill_points": self.skill_points, "spell_picks": self.spell_picks,
            "can_level_up": self.can_level_up,
            "learnable_spells": [s.key for s in self.learnable_spells()] if self.spell_picks else [],
            "spells": [{"key": s.key, "name": s.name, "realm": s.realm, "level": s.level, "cost": s.cost,
                        "target": s.target, "max_power": self.power_limit(s), "description": s.describe()}
                       for s in sorted((SPELL_BY_KEY[k] for k in self.spells), key=lambda s: (s.realm, s.level, s.name))],
            "equipment": {slot: (it.key if it else None) for slot, it in self.equipment.items()},
            "inventory": [self._item_row(it, None, 1) for it in self.inventory]
                         + [self._item_row(it, slot, 1) for slot, it in self.equipment.items()
                            if it and not it.stackable]
                         + [self._item_row(it, next((s for s, e in self.equipment.items() if e is it), None), n)
                            for it, n in self.stacks()],
            "ammo": self.ammo_status(),
            "attacks": [{"name": p.name, "damage": str(p.dice), "to_hit": round(self.to_hit_base() + p.to_hit),
                         "attacks": p.attacks, "swings": p.swings, "range": R.RANGE_NAMES[p.reach]}
                        for p in self.attack_profiles()],
            "conditions": sorted(self.conditions),
            "abilities": sorted(self.abilities),
            "past_classes": list(self.past_classes),
            "higher_dao": {"name": h.name, "text": h.text, "open": self.higher_dao is not None}
            if (h := self._higher()) else None,
            "roots": [ELEMENT_BY_KEY[k].name if k else "" for k in self.roots],
            "closed": [ELEMENT_BY_KEY[k].name for k in self.closed_elements],
            "sight": self.sight,
            "blood": {"key": self.blood, "name": b.name, "line": b.is_bloodline, "stage": STAGE_NAMES[self.blood_stage],
                      "text": ("" if self.blood_stage else f"wakes at level {STEPS[1][0]}; ") + lineage.stage_words(b, self.blood_stage)}
            if self.blood and (b := BLOOD_BY_KEY[self.blood]) else None,
            "techniques": [{"key": k, "name": TECHNIQUE_BY_KEY[k].name, "depth": d, "text": TECHNIQUE_BY_KEY[k].texts[d - 1]}
                           for k, d in self.techniques.items()],
            "body_options": self.body_options(), "body_obstacle": self.body_obstacle(), "body_price": self.body_price,
            "body_level": STEPS[self.body_steps][0] if self.body_options() else 0,
            "element": ELEMENT_BY_KEY[self.element].name if self.element else None,
            "path": PATH_BY_KEY[self.path].name if self.path else None,
            "element_waits": self.element is None and bool(self.element_options()),
            "path_waits": self.path is None and bool(self.path_options()),
        }


def create_character(name: str, race: str, cls: str, sex: str = "female", seed=None, rng=None,
                     bonus: int | None = None, allocate: dict | None = None, spells: list[str] | None = None,
                     kit: bool = True, rules: Rules = DEFAULT_RULES, blood: str | None = None, element: str | None = None,
                     technique: str | None = None, attributes: dict | None = None) -> Character:
    """Roll a level 1 character. ``race`` is a people, for Yao and half-Yao with their blood: "yao:fox"; without
    one a fitting bloodline is drawn. ``element`` and ``technique``: see ``Character``.

    ``bonus`` fixes the bonus points; otherwise they are rolled, and rolled again
    until they reach the minimum the class asks of this race (as players do).
    ``allocate`` spends them by hand ({"str": 3, ...}); what is left over goes to
    the class's requirements first and then to its primary attributes.
    ``attributes`` fixes all of them instead, karma too; there are no bonus points then.
    """
    rng = rng or py_rng("character", name, race, cls, sex, seed if seed is not None else 0)
    c = character_class(cls)
    race, told = lineage.split(race)
    prof = race_profile(race)
    if c.sex and rules.valkyrie_female_only and sex != c.sex:
        raise ValueError(f"only {c.sex} characters can become {an(c.name)}")
    ch = Character(name, race, cls, sex, rules, blood or told or None, element, technique)
    need = points_needed(race, cls, sex, rules, ch.blood)
    if attributes is not None:
        short = {a: v for a, v in c.requirements.items() if attributes[a] < v}
        if short:
            raise ValueError(f"{an(c.name)} needs " + ", ".join(f"{R.ATTRIBUTE_NAMES[a]} {v}" for a, v in short.items()))
        bonus = need = 0
    if bonus is None:
        bonus = roll_bonus_points(rng)
        tries = 0
        while bonus < need and tries < 200:
            bonus = roll_bonus_points(rng)
            tries += 1
        bonus = max(bonus, need)
    elif bonus < need:
        raise ValueError(f"{an(prof.name)} needs {need} bonus points to become {an(c.name)}, only {bonus} given")
    ch.bonus_points = bonus
    ch.attributes["kar"] = rng.randint(3, 15)
    if rules.sex_modifiers and sex == "female":
        ch.attributes["str"] = max(1, ch.attributes["str"] - 2)
        ch.attributes["per"] += 1
        ch.attributes["kar"] += 1
    if attributes is not None:
        ch.attributes.update(attributes)
    left = bonus
    cap = rules.attribute_cap
    for a, v in (allocate or {}).items():
        v = min(v, left, cap - ch.attributes[a])
        ch.attributes[a] += v
        left -= v
    for a, v in c.requirements.items():
        short = max(0, v - ch.attributes[a])
        if short > left:
            raise ValueError(f"allocation leaves too few points for the {c.name}'s {R.ATTRIBUTE_NAMES[a]} {v}")
        ch.attributes[a] += short
        left -= short
    order = [a for a in c.primary if a in ATTRIBUTES] + [a for a in ("vit", "spd", "dex", "str", "int", "pie", "per")]
    i = 0
    while left > 0 and any(ch.attributes[a] < cap for a in order):
        a = order[i % len(order)]
        i += 1
        if ch.attributes[a] < cap:
            ch.attributes[a] += 1
            left -= 1
    if ch.old_people:
        ch.roots = roll_roots(py_rng("roots", name, race, cls, sex, *ch.attributes.values()), race, ch.attributes)
    # skills
    for s in c.primary:
        if s in SKILL_BY_KEY:
            ch.skills[s] = 6 + rng.randint(1, 8)
    for family in ch.families:
        ch.skills[family] = max(ch.skill(family), 8 + rng.randint(1, 8))
    for s in ("oratory",):
        if c.spellbooks and c.may_learn(s):
            ch.skills[s] = max(ch.skill(s), 5 + rng.randint(1, 6))
    for known in (CRAFT_TALENTS.get(race, {}), CRAFT_TALENTS.get(cls, {})):
        for s, v in known.items():
            ch.skills[s] = ch.skill(s) + v
    # hit points, stamina
    ch.max_hp = ch.hp = ch._hp_gain(rng, first=True) + rules.starting_hp_bonus
    ch._lower_miss_chance(rng)
    ch._refresh()
    ch.stamina = ch.max_stamina
    # spells
    if c.spell_level(1):
        picks = list(spells or [])
        if not picks:
            for book in c.spellbooks:
                picks += [k for k in _FIRST_SPELLS[book] if k not in picks][:2]
        ch.spell_picks = len(picks)
        for k in picks:
            ch.learn_spell(k)
    ch._settle_body()
    # equipment
    if kit:
        for key in STARTING_KIT[cls]:
            it = ITEM_BY_KEY[key]
            if it.stackable:
                ch.give(it, STARTING_STACKS.get(key, it.bundle))
                if it.kind == "weapon" and ch.can_use(it) and ch.equipment["weapon"] is None \
                        and "unarmed" not in c.abilities:
                    ch.equip(it)
            elif not ch.can_use(it):
                ch.inventory.append(it)
            elif it.kind == "weapon" and "unarmed" in c.abilities:
                ch.inventory.append(it)
            elif it.slot == "weapon" and ch.equipment["weapon"] is None:
                ch.equip(it)
            elif it.kind == "weapon" and it.hands == 1 and ch.equipment["weapon"] and ch.equipment["weapon"].hands == 1 \
                    and ch.equipment["offhand"] is None and it.reach == R.SHORT and not ch.equipment["weapon"].ammo:
                ch.equip(it, "offhand")
            elif it.slot and it.kind != "weapon" and ch.equipment[it.slot] is None \
                    and not (it.slot == "offhand" and ch.equipment["weapon"] and ch.equipment["weapon"].hands == 2):
                ch.equip(it)
            else:
                ch.inventory.append(it)
        w = ch.equipment["weapon"]
        skill = w.skill if w else "hands_feet"
        if c.may_learn(skill):
            ch.skills[skill] = max(ch.skill(skill), 8 + rng.randint(1, 6))
        ch.gold = 50 + rng.randint(0, 100)
    return ch


POUCH_BEASTS = 3                # spirit beasts that rest in the beast pouch of a party at most


class Party:
    """Up to six characters in marching order; the first three stand in front. A spirit beast takes a place like everybody else."""

    def __init__(self, members: list[Character] | None = None, rules: Rules = DEFAULT_RULES):
        self.rules = rules
        self.members: list[Character] = []
        self.lit = True                             # torches or a lantern light the way; put out, the sight of each counts
        self.lamp: str | None = None                # what burns, and the minutes a torch has left; None: not counted, see ``play.light``
        self.fuel = 0
        self.made: dict[str, list[float]] = {}      # item key -> what each piece the party made itself is worth to a shop
        self.pouch: list = []                       # spirit beasts that rest: they neither fight nor learn
        self.waiting: list[Character] = []          # heroes who stay behind at the inns, to be called again at any of them
        for m in members or []:
            self.add(m)

    def sees_in(self, dark: int) -> bool:
        """Do all who are up see without a light in this darkness (1 moonlight, 2 total)?"""
        return all(not lineage.BLINDNESS[m.sight][dark] for m in self.members if m.alive)

    def pieces(self, key: str) -> int:
        """How many of an item the party has, worn ones included."""
        return sum(m.ammo.get(key, 0) + sum(i.key == key for i in m.inventory)
                   + sum(i is not None and i.key == key and not i.stackable for i in m.equipment.values()) for m in self.members)

    def made_worth(self, key: str) -> list[float]:
        """The worth of every self-made piece of an item the party has at hand, the lowest first."""
        return sorted(self.made.get(key, ()))[:self.pieces(key)] if key in self.made else []

    def prune_made(self, elsewhere: dict | None = None) -> None:
        """Forget self-made pieces that are used up. ``elsewhere``: item key -> pieces the party has left lying
        and may still pick up; those stay self-made."""
        for key in list(self.made):
            kept = sorted(self.made[key])[:self.pieces(key) + sum(m.left.get(key, 0) for m in self.members)
                                            + (elsewhere or {}).get(key, 0)]
            if kept:
                self.made[key] = kept
            else:
                del self.made[key]

    def note_made(self, key: str, worth: float, n: int = 1) -> None:
        """``n`` pieces were just made; call it once they are in the packs."""
        self.made[key] = sorted(self.made.get(key, []) + [worth] * n)

    def forget_made(self, key: str, n: int = 1) -> None:
        """``n`` pieces leave the party; self-made ones go first."""
        left = sorted(self.made.pop(key, ()))[n:]
        if left:
            self.made[key] = left

    def add(self, ch: Character) -> None:
        if len(self.members) >= self.rules.party_size:
            raise ValueError(f"a party holds at most {self.rules.party_size} characters")
        self.members.append(ch)
        self._count()

    def remove(self, ch: Character) -> None:
        self.members.remove(ch)
        ch.party_of = self.rules.party_size
        self._count()

    def _count(self) -> None:
        """Tell the members how many share the packing: a small party packs more each, see ``bags.pack_slots``. Beasts carry nothing."""
        for m in self.members:
            m.party_of = max(1, sum(not m.is_beast for m in self.members))

    # -------------------------------------------------- beasts and changing places
    @property
    def beast_room(self) -> int:
        """How many more spirit beasts can come along, at the side of the party or in the pouch."""
        return self.rules.party_size - len(self.members) + POUCH_BEASTS - len(self.pouch)

    def welcome(self, beast) -> bool:
        """A new spirit beast takes a free place, else it rests in the pouch. False when there is no room at all."""
        if len(self.members) < self.rules.party_size:
            self.add(beast)
        elif len(self.pouch) < POUCH_BEASTS:
            self.pouch.append(beast)
        else:
            return False
        return True

    def call(self, beast, instead=None) -> None:
        """Let a resting beast out. ``instead``: the beast that goes into the pouch for it, in its place."""
        if instead is None:
            self.add(beast)
            self.pouch.remove(beast)
            return
        if not instead.is_beast:
            raise ValueError(f"{instead.name} does not fit into the pouch")
        self.pouch[self.pouch.index(beast)] = instead
        self.members[self.members.index(instead)] = beast
        self._count()

    def send_to_rest(self, beast) -> None:
        if not beast.is_beast:
            raise ValueError(f"{beast.name} does not fit into the pouch")
        if len(self.pouch) >= POUCH_BEASTS:
            raise ValueError(f"the pouch holds at most {POUCH_BEASTS} beasts")
        self.remove(beast)
        self.pouch.append(beast)

    def set_free(self, beast) -> None:
        """The beast goes its own way, for good."""
        if beast in self.pouch:
            self.pouch.remove(beast)
        elif beast.is_beast:
            self.remove(beast)

    def leave_behind(self, hero: Character) -> None:
        """A hero stays at the inn with everything they carry. Somebody must be left to lead."""
        if hero.is_beast:
            raise ValueError(f"{hero.name} does not wait at an inn")
        if not any(m.alive and not m.is_beast for m in self.members if m is not hero):
            raise ValueError(f"nobody else could lead the party without {hero.name}")
        self.remove(hero)
        self.waiting.append(hero)

    def fetch(self, hero: Character) -> None:
        """A hero who waited comes along again."""
        self.add(hero)
        self.waiting.remove(hero)

    def move(self, ch: Character, position: int) -> None:
        self.members.remove(ch)
        self.members.insert(position, ch)

    @property
    def front(self) -> list[Character]:
        return self.members[: self.rules.front_row]

    @property
    def back(self) -> list[Character]:
        return self.members[self.rules.front_row:]

    @property
    def alive(self) -> list[Character]:
        return [m for m in self.members if m.alive]

    @property
    def level(self) -> float:
        return sum(m.level for m in self.members) / max(1, len(self.members))

    @property
    def gold(self) -> int:
        return sum(m.gold for m in self.members)

    def rest(self) -> None:
        for m in self.members + self.pouch:
            m.rest()

    def __iter__(self):
        return iter(self.members)

    def __len__(self):
        return len(self.members)

    def sheet(self) -> list[dict]:
        return [m.sheet() for m in self.members]


def create_party(specs: list[tuple], seed=0, rules: Rules = DEFAULT_RULES) -> Party:
    """``specs``: (name, race, class) or (name, race, class, sex) per member."""
    party = Party(rules=rules)
    for spec in specs:
        name, race, cls, *rest = spec
        sex = rest[0] if rest else ("female" if character_class(cls).sex == "female" else "male")
        party.add(create_character(name, race, cls, sex, seed=seed, rules=rules))
    return party
