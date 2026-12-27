"""Spirit beasts: companions that take the place of a party member.

    pup = spirit_beast("wolf", owner=hero, seed=7)      # level 1, a ``Character`` without gear, skills or purse
    party.welcome(pup)                                  # into a free place, else into the beast pouch
    enc.round({hero: Tame(wolf)})                       # or won over in a fight, see ``taming_chance``

A beast carries one of the twelve bloodlines of ``lineage``, and with it the gift of that blood. It gains experience like
everybody else, but has nothing to choose: levels, spells and the stages of its blood come by themselves. What gear gives
the others by and by, armour, accuracy and force, grows with its level (``HIDE``, ``AIM``, ``MIGHT``).
"""
from __future__ import annotations

from dataclasses import dataclass

from ..core import py_rng
from ..names import make_name
from . import rules as R
from .actor import AttackProfile
from .character import Character, LevelUp, starting_attributes
from .classes import CharacterClass
from .lineage import BLOOD_BY_KEY, STEPS
from .races import RaceProfile
from .rules import DEFAULT_RULES, REALMS, Dice, Rules, clamp

SPIRIT_BEAST = "spirit_beast"
AGES = ("young", "grown", "ancient")            # by stage of the blood, at the levels of ``lineage.STEPS``

# what a beast has by level, between these points in a straight line. Measured against heroes with the gear of their
# level: ``tools/balance/beasts.py``
HIDE = ((1, 2), (5, 11), (9, 19), (20, 31), (33, 41), (50, 55))         # armour, in points of armour class
AIM = ((1, 5), (9, 30), (20, 48), (50, 70))                             # percent to hit
MIGHT = ((1, 5.5), (5, 11), (9, 19), (20, 50), (33, 85), (50, 125))     # damage of a round in which every blow lands
GENTLE = 0.6                                   # share of ``MIGHT`` of the beasts that live by their spells
BLOWS = (1, 6, 14, 26)                          # levels at which a beast bites and claws once more

TAME_BELOW = 0.5                                # share of its hit points down to which a beast must be worn
KINDRED = 20                                    # percent more for whoever carries the same blood


@dataclass(frozen=True)
class BeastKind:
    key: str                        # that of its bloodline
    name: str
    text: str
    weight: int                     # how often one is met by chance
    attacks: tuple[str, ...]        # attack modes
    spells: tuple[tuple[str, int], ...] = ()        # spells it finds in its blood, with the level of each
    flying: bool = False
    shy: int = 0                    # percent harder to tame
    species: tuple[str, ...] = ()   # wild creatures that become one

    @property
    def element(self) -> str:
        return BLOOD_BY_KEY[self.key].elements[0]

    @property
    def gentle(self) -> bool:
        """Does it live by its spells rather than by its claws?"""
        return bool(self.spells)


_K = BeastKind
SPIRIT_BEASTS: tuple[BeastKind, ...] = (
    _K("wolf", "Spirit Wolf", "hunts in a pack and tears at whatever a companion has struck", 12, ("bite",),
       species=("wolf", "giant_wolf", "ice_wolf", "killer_wolf", "coyote", "dingo", "attack_dog", "hyena")),
    _K("tiger", "Spirit Tiger", "strong claws that may kill with one blow", 10, ("claw", "bite"),
       species=("tiger", "giant_tiger", "lion", "leopard", "jaguar", "cougar", "lynx", "cheetah")),
    _K("fox", "Spirit Fox", "hides behind images of itself and clouds the mind of its foes", 12, ("bite",),
       (("sleep", 1), ("confusion", 8), ("psionic_blast", 14), ("spooks", 22), ("mind_flay", 32)), species=("fox", "arctic_fox")),
    _K("tortoise", "Spirit Tortoise", "slow, and hardly anything gets through its shell", 12, ("bite",),
       species=("desert_tortoise", "snapping_turtle", "sea_turtle", "stone_basilisk")),
    _K("serpent", "Spirit Serpent", "its bite poisons, and no poison harms it", 12, ("bite",),
       species=("rattlesnake", "giant_rattlesnake", "python", "medusalizard", "swallower", "wyvern")),
    _K("ape", "Spirit Ape", "strikes, and in its fury strikes again", 12, ("bash", "punch"), species=("gorilla", "capuchin", "satyr")),
    _K("crane", "Spirit Crane", "its mana flows back in a fight, and its holy light strikes hard", 10, ("thrust",),
       (("make_wounds", 1), ("magic_missile", 6), ("heal_wounds", 16), ("word_of_death", 28)), True, species=("heron", "albatross")),
    _K("crow", "Golden Crow", "carries the light of the sun, which blinds foes and burns the undead", 8, ("bite",),
       (("energy_blast", 1), ("blinding_flash", 8), ("fireball", 14), ("lightning", 20), ("nuclear_blast", 32)), True, species=("raven",)),
    _K("peng", "Peng", "rides the wind and is hard to hit", 8, ("claw", "bite"), flying=True,
       species=("eagle", "peregrine_falcon", "roc", "storm_hawk")),
    _K("qilin", "Qilin", "heals its companions", 3, ("kick",),
       (("heal_wounds", 1), ("bless", 6), ("cure_poison", 14), ("healfull", 22), ("whipping_rocks", 10)), shy=20, species=("unicorn",)),
    _K("phoenix", "Phoenix", "breathes fire into its spells and rises from a deadly blow", 2, ("claw",),
       (("energy_blast", 1), ("fireball", 6), ("heal_wounds", 12), ("firestorm", 20), ("nuclear_blast", 30)), True, 30, ("phoenix",)),
    _K("dragon", "Dragon", "breathes lightning on a whole group of foes", 2, ("claw", "bite"), flying=True, shy=30,
       species=("drake_hatchling", "dragon_puppy", "dragon")),
)
BEAST_BY_KEY = {k.key: k for k in SPIRIT_BEASTS}
KIND_OF = {s: k for k in SPIRIT_BEASTS for s in k.species}


@dataclass(frozen=True)
class _BeastProfile(RaceProfile):
    title: str = ""

    @property
    def name(self) -> str:
        return self.title


class _BeastClass(CharacterClass):
    def may_learn(self, skill: str) -> bool:
        return False


def _class_of(k: BeastKind) -> CharacterClass:
    hp = ("1d4+2", "1d4+1") if k.gentle else ("1d5+5", "1d5+2")
    return _BeastClass(SPIRIT_BEAST, "Spirit Beast", {}, *hp, "1d4" if k.gentle else "1d4+1", 1250, 330000, 5, 0.4 if k.gentle else 1.0,
                       primary=BLOOD_BY_KEY[k.key].up, abilities=("unarmed",))


_CLASS = {k.key: _class_of(k) for k in SPIRIT_BEASTS}
_PROFILE = {k.key: _BeastProfile(SPIRIT_BEAST, starting_attributes("human"), {r: 0 for r in REALMS}, "medium",
                                 abilities=("flying",) if k.flying else (), title=k.name) for k in SPIRIT_BEASTS}


def _at(curve, level: int) -> float:
    """The value of a curve of (level, value) points at a level."""
    for (a, x), (b, y) in zip(curve, curve[1:]):
        if level <= b:
            return x + (y - x) * (level - a) / (b - a)
    return curve[-1][1]


class SpiritBeast(Character):
    """A ``Character`` for everything a party does with its members, without hands, pack or purse."""
    is_beast = True

    def __init__(self, name: str, kind: str, sex: str = "female", rules: Rules = DEFAULT_RULES, master: str = ""):
        if kind not in BEAST_BY_KEY:
            raise ValueError(f"unknown spirit beast {kind!r}; known: {', '.join(BEAST_BY_KEY)}")
        self.blood = None                           # a plain human until the blood is in
        super().__init__(name, "human", "fighter", sex, rules)
        self.race = self.cls_key = SPIRIT_BEAST
        self.blood, self.blood_stage = kind, 1
        self.roots = self._inborn_roots(BEAST_BY_KEY[kind].element)
        self.techniques = {}
        self.master = master                        # who tamed or raised it
        b = BLOOD_BY_KEY[kind]
        for a, v in [(a, 3) for a in b.up] + [(a, -3) for a in b.down]:
            self.attributes[a] += v
        self.kinds = frozenset({"animal", *(("flying",) if "flying" in self.profile.abilities else ())})
        self.new_levels: list[LevelUp] = []         # not yet told to the player: a beast asks nobody before it grows
        self._refresh()

    # ------------------------------------------------------------- definitions
    @property
    def kind(self) -> BeastKind:
        return BEAST_BY_KEY[self.blood]

    @property
    def cls(self) -> CharacterClass:
        return _CLASS[self.blood] if self.blood else super().cls

    @property
    def profile(self) -> RaceProfile:
        return _PROFILE[self.blood] if self.blood else super().profile

    @property
    def people(self) -> None:
        return None

    @property
    def age(self) -> str:
        return AGES[self.blood_stage - 1]

    # --------------------------------------------------------------- no choices
    def body_options(self) -> list[dict]:
        return []

    def element_options(self) -> tuple:
        return ()

    def learnable_spells(self) -> list:
        return []

    def meets(self, cls: str) -> bool:
        return False

    def mixes(self, spell) -> bool:
        return True                     # its spells are in its blood: they need no words and never fail

    def _auto_train(self, rng, trainer: bool = False) -> dict:
        return {}

    # ------------------------------------------------------------------ no hands
    def can_use(self, it) -> bool:
        return False

    def room_for(self, it) -> int:
        return 0

    def equip(self, it, slot: str | None = None) -> None:
        raise ValueError(f"{self.name} is a beast and cannot use that")

    # --------------------------------------------------------------------- fight
    def base_armor_class(self) -> int:
        return super().base_armor_class() - round(_at(HIDE, self.level))

    def attack_profiles(self, rules: Rules | None = None) -> list[AttackProfile]:
        """Teeth and claws. A beast leaps, so it reaches the first two groups of foes from either row."""
        blows = sum(self.level >= lv for lv in BLOWS)
        claws = self.gift("claws")
        each = _at(MIGHT, self.level) * (GENTLE if self.kind.gentle else 1) / blows
        rolled = max(1, round(each * 0.7 / 3.5))
        dice = Dice(rolled, 6, max(0, round(each - rolled * 3.5)) + self.damage_bonus() + claws) if each >= 5 \
            else Dice(1, max(2, round(2 * each - 1)), self.damage_bonus() + claws)
        mode = self.kind.attacks[0]
        return [AttackProfile(mode.capitalize(), dice, mode, None, round(_at(AIM, self.level)), R.EXTENDED, 1, blows)]

    def weapon_modes(self) -> tuple[str, ...]:
        return self.kind.attacks

    # -------------------------------------------------------------------- levels
    def gain_xp(self, amount: int, rng=None, auto: bool = True) -> list[LevelUp]:
        """A beast grows at once, whatever ``auto`` says: there is nothing to ask the player."""
        ups = super().gain_xp(amount, rng)
        self.new_levels += ups
        return ups

    def level_up(self, rng=None, spells=None, auto_train: bool = True, auto_spells: bool = True, trainer: bool = False) -> LevelUp:
        up = super().level_up(rng)
        self.skill_points = self.spell_picks = up.skill_points = 0
        stage = sum(self.level >= lv for lv, _ in STEPS)
        if stage > self.blood_stage:
            self.blood_stage = stage
            up.news = f"{self.age} now: {BLOOD_BY_KEY[self.blood].texts[stage - 1]}"
        up.spells = self._wake_spells()
        self._refresh()
        self._settle_body()
        self.stamina = self.max_stamina
        return up

    def _wake_spells(self) -> list[str]:
        new = [s for s, lv in self.kind.spells if lv <= self.level and s not in self.spells]
        for s in new:
            self.learn_spell(s, force=True)
        return new


def beast_name(rng) -> str:
    return make_name(rng, 1, 2)


def spirit_beast(kind: str, owner=None, name: str | None = None, seed=0, level: int = 1, rules: Rules = DEFAULT_RULES) -> SpiritBeast:
    """A spirit beast of a kind (``SPIRIT_BEASTS``). ``owner``: a character or a name."""
    master = getattr(owner, "name", owner) or ""
    rng = py_rng("spirit beast", kind, master, seed)
    beast = SpiritBeast(name or beast_name(rng), kind, rng.choice(("female", "male")), rules, master)
    beast.attributes["kar"] = rng.randint(3, 15)
    for i in range(8):                                  # the bonus points of a usual roll, see ``roll_bonus_points``
        a = ("vit", "spd", *BLOOD_BY_KEY[kind].up)[i % 4]
        beast.attributes[a] = min(rules.attribute_cap, beast.attributes[a] + 1)
    beast.max_hp = beast.hp = beast._hp_gain(rng, first=True) + rules.starting_hp_bonus
    beast._lower_miss_chance(rng)
    beast._wake_spells()
    beast._refresh()
    beast._settle_body()
    beast.stamina = beast.max_stamina
    beast.rise_to(level, rng)
    return beast


def random_kind(rng) -> str:
    """A kind by chance, the great beasts of legend rarely."""
    return rng.choices(SPIRIT_BEASTS, [k.weight for k in SPIRIT_BEASTS])[0].key


def heroes(members) -> list:
    """Those of ``members`` who have hands, a pack and a purse. If only beasts are left, they must do."""
    members = list(members)
    return [m for m in members if not getattr(m, "is_beast", False)] or members


# ------------------------------------------------------------------- taming
def tame_kind(foe) -> BeastKind | None:
    """What a wild creature becomes when it is tamed; None for all that never follow anyone."""
    t = getattr(foe, "template", None)
    return None if t is None or foe.summoned or foe.deathless else KIND_OF.get(t.key)


def taming_chance(tamer, foe) -> int:
    """Percent chance that a wild beast gives in to a character; 0 while it is too strong or if it is no such beast.
    Wounds, experience and personality count, karma a little, and kindred blood a lot."""
    kind = tame_kind(foe)
    if kind is None or tamer.is_beast or not foe.in_fight or foe.hp > foe.max_hp * TAME_BELOW:
        return 0
    v = 20 + 50 * (1 - foe.hp / foe.max_hp) + 4 * (tamer.level - foe.level) + 2 * (tamer.attr("per") - 10) + (tamer.attr("kar") - 10)
    return round(clamp(v + KINDRED * (tamer.blood == kind.key) - kind.shy, 5, 90))
