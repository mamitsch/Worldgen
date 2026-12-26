"""What characters and monsters have in common in a fight."""
from __future__ import annotations

import itertools
from dataclasses import dataclass, field

from . import rules as R
from .legends import FIRST_STRIKE
from .rules import DEFAULT_RULES, Dice, Rules, clamp

_uid = itertools.count(1)


@dataclass
class Condition:
    turns: int                  # rounds left, ``rules.PERMANENT`` until cured
    strength: int = 1


@dataclass(frozen=True)
class AttackProfile:
    """One way an actor can attack this round."""
    name: str
    dice: Dice
    mode: str = "swing"
    skill: str | None = None        # weapon skill used (characters)
    to_hit: int = 0                 # percent
    reach: int = R.SHORT
    attacks: int = 1
    swings: int = 1
    crit: int = 0                   # percent chance of a killing blow on a hit
    condition: str | None = None    # inflicted on a hit ...
    chance: int = 0                 # ... with this chance, if not resisted
    realm: str | None = None        # realm of the condition or of an area attack
    area: bool = False              # hits a whole group, no to-hit roll (breath)
    stamina: int = 1                # stamina per swing
    offhand: bool = False
    uses: str | None = None         # key of the stack one piece of which each swing uses up


class Actor:
    """Base of ``Character`` and ``Monster``. Subclasses fill in the numbers."""

    name: str = "?"
    level: int = 1
    hp: int = 1
    max_hp: int = 1
    stamina: int = 1
    max_stamina: int = 1
    is_character = False

    def _init_actor(self):
        self.uid = next(_uid)
        self.conditions: dict[str, Condition] = {}
        self.fled = False
        self.summoned = False
        self.kinds: frozenset[str] = frozenset()
        self.abilities: frozenset[str] = frozenset()
        self.immune: frozenset[str] = frozenset()

    # ------------------------------------------------------------ to override
    def attr(self, key: str) -> int:
        raise NotImplementedError

    def skill(self, key: str) -> int:
        return 0

    def base_armor_class(self) -> int:
        return 10

    def base_resist(self, realm: str) -> int:
        return 0

    def attack_profiles(self, rules: Rules = DEFAULT_RULES) -> list[AttackProfile]:
        return []

    def to_hit_base(self, rules: Rules = DEFAULT_RULES) -> float:
        return rules.base_to_hit + rules.to_hit_per_level * min(self.level, rules.to_hit_level_cap)

    def castable(self) -> list:
        """Spells the actor knows."""
        return []

    def max_power(self, spell) -> int:
        return 0

    def spell_points(self, realm: str) -> int:
        return 0

    def pay(self, spell, power: int) -> None:
        pass

    def use_skill(self, key: str, rng, rules: Rules = DEFAULT_RULES, lessons: int = 1) -> bool:
        """Practice after a success. Callers decide whether the success was worth learning from."""
        return False

    def branch(self, skill: str) -> str | None:
        """The version of a skill the actor has chosen, see ``branches``."""
        return None

    def spell_mods(self, spell) -> dict:
        return {}

    def killing_blow(self, helpless: bool = False, hidden: bool = False) -> int:
        """Percent chance that a hit kills outright, before the target's level counts."""
        return 0

    def dao_mod(self, key: str) -> int:
        """Bonus of the elementary Dao, see ``dao``."""
        return 0

    def gift(self, key: str) -> int:
        """Stage (1 to 3) of the gift of an ancestry or bloodline, 0 without it, see ``lineage``."""
        return 0

    def body_mod(self, key: str) -> int:
        """What blood and body techniques add, see ``lineage``."""
        return 0

    def legend(self, skill: str) -> int:
        """0, or 1 for Legendary and 2 for Divine, see ``legends``."""
        return 0

    @property
    def dao_strike(self) -> tuple:
        """Condition and percent chance that a higher Dao adds to the hits of a weapon."""
        return None, 0

    @property
    def higher_dao(self) -> str | None:
        return None

    @property
    def wound(self) -> str:
        """The harm this actor's killing blow leaves on a foe that survives it."""
        return R.WEAKENED

    @property
    def deathless(self) -> bool:
        """Bosses and unique monsters: no single blow or spell kills them outright, it wounds them."""
        return False

    def mixes(self, spell) -> bool:
        """Is the spell mixed by an alchemist rather than spoken? Such spells never fail, silenced or not."""
        return False

    def is_worthy(self, foe: "Actor", rules: Rules = DEFAULT_RULES, level: float | None = None) -> bool:
        """Can this actor still learn from fighting ``foe``?"""
        return foe.level >= (self.level if level is None else min(level, self.level)) - rules.worthy_levels

    # -------------------------------------------------------------- conditions
    def has(self, cond: str) -> bool:
        return cond in self.conditions

    def strength(self, cond: str) -> int:
        c = self.conditions.get(cond)
        return c.strength if c else 0

    def add_condition(self, cond: str, turns: int, strength: int = 1) -> bool:
        """Returns False when the actor is immune."""
        if cond in self.immune or not self.alive:
            return False
        old = self.conditions.get(cond)
        if old and old.turns != R.PERMANENT and turns != R.PERMANENT:
            turns = max(old.turns, turns)
        elif old and old.turns == R.PERMANENT:
            turns = R.PERMANENT
        self.conditions[cond] = Condition(turns, max(strength, old.strength if old else 0))
        if cond in R.HELPLESS:
            self.conditions.pop(R.HIDDEN, None)
        return True

    def cure(self, cond: str) -> bool:
        return self.conditions.pop(cond, None) is not None

    @property
    def alive(self) -> bool:
        return R.DEAD not in self.conditions

    @property
    def in_fight(self) -> bool:
        """Still counts for its side: alive, present and not turned to stone."""
        return self.alive and not self.fled and R.STONED not in self.conditions

    @property
    def can_act(self) -> bool:
        return self.in_fight and not any(c in self.conditions for c in R.HELPLESS)

    @property
    def helpless(self) -> bool:
        return any(c in self.conditions for c in R.HELPLESS)

    # ------------------------------------------------------------------ numbers
    def armor_class(self) -> int:
        ac = self.base_armor_class()
        ac -= self.strength(R.BLESSED) + self.strength("armored") + 2 * self.strength(R.EMPOWERED)
        ac += self.strength("armormelt")
        ac += 4 * self.has(R.BLINDED) + 2 * self.has(R.IRRITATED) + 2 * self.has(R.SLOWED)
        ac -= 2 * self.has(R.HASTED) + 2 * self.has(R.DEFENDING) + 3 * self.has(R.BLINKING)
        ac += 3 * self.has("berserk")
        return ac

    def resist(self, realm: str) -> int:
        r = self.base_resist(realm)
        r += self.strength("ward:" + realm) + self.strength("ward:all")
        r -= 10 * self.strength(R.WEAKENED)
        return r

    def initiative(self, rng, rules: Rules = DEFAULT_RULES) -> int:
        v = 2 * self.attr("spd") + self.attr("dex") + self.level // 2 + rng.randint(1, 10)
        v += self.skill("snake_speed") // 10 + FIRST_STRIKE[self.legend("snake_speed")]
        v += 10 * self.has(R.HASTED) - 10 * self.has(R.SLOWED)
        return v

    # -------------------------------------------------------------------- state
    def take_damage(self, amount: int) -> int:
        amount = max(0, int(amount))
        self.hp -= amount
        if amount and R.ASLEEP in self.conditions:
            del self.conditions[R.ASLEEP]
        if self.hp <= 0:
            self.die()
        return amount

    def die(self):
        self.hp = 0
        self.conditions = {R.DEAD: Condition(R.PERMANENT)}

    def heal(self, amount: int) -> int:
        if not self.alive:
            return 0
        before = self.hp
        self.hp = min(self.max_hp, self.hp + max(0, int(amount)))
        return self.hp - before

    def spend_stamina(self, amount: int) -> bool:
        """Returns True when the actor has just passed out from exhaustion."""
        self.stamina = max(0, self.stamina - amount)
        if self.stamina == 0 and self.alive and R.ASLEEP not in self.conditions:
            self.add_condition(R.ASLEEP, 3)
            self.stamina = max(1, self.max_stamina // 5)
            return True
        return False

    def restore_stamina(self, amount: int) -> int:
        before = self.stamina
        self.stamina = min(self.max_stamina, self.stamina + max(0, int(amount)))
        return self.stamina - before

    def regen(self) -> int:
        """Hit points regained (or lost, if negative) at the end of each round."""
        return 1 + self.level // 6 if "regeneration" in self.abilities else 0

    def tick_conditions(self) -> list[str]:
        """End of round: count durations down, return the conditions that ended."""
        ended = []
        for cond, c in list(self.conditions.items()):
            if c.turns == R.PERMANENT:
                continue
            c.turns -= 1
            if c.turns <= 0:
                del self.conditions[cond]
                ended.append(cond)
        return ended

    def __repr__(self) -> str:
        return f"<{type(self).__name__} {self.name} L{self.level} {self.hp}/{self.max_hp}>"
