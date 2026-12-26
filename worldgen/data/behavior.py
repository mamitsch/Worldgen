"""How creatures behave in the life simulation: how far they roam, how restless they are, what they eat.

This is the "monster config" of ``worldgen/sim``. Every creature kind has a
default ``Behavior``; single species can deviate in ``SPECIES``. ``roam`` is
the important number: the distance in voxels a creature strays from the place
the generator put it. A construct guards its spot (roam 3), a deer wanders
its wood (roam 20), a dragon patrols a whole valley (roam 48).

A game can change any of it at run time without touching this table, see
``SimConfig.roam_scale``, ``SimConfig.monster_roam_scale`` and
``SimConfig.overrides`` in ``worldgen/sim/life.py``.
"""
from __future__ import annotations

from dataclasses import dataclass, replace

from . import fauna as A

GRAZER, HUNTER, NONE = "grazer", "hunter", "none"      # diet
SHY, NEUTRAL, HOSTILE = "shy", "neutral", "hostile"    # temper: what it does when it notices the party
DAY, NIGHT, ANY = "day", "night", "any"                # active: when it is up and about


@dataclass(frozen=True)
class Behavior:
    roam: int                 # voxels it strays from its home (the place it was generated at)
    pace: float               # chance to move in a tick: 0 = rooted, 1 = always on the move
    diet: str = NONE          # grazer: eats the forage of the land; hunter: hunts grazers; none: does not eat
    temper: str = NEUTRAL     # shy: flees from the party; hostile: comes for it; neutral: ignores it
    senses: int = 6           # voxels at which it notices the party
    chase: int = 0            # voxels beyond its roam range a hostile creature follows the party
    herd: float = 0.0         # pull towards the middle of its pack (0 = loner)
    active: str = ANY         # day | night | any: outside its hours it mostly rests and notices less


KINDS: dict[str, Behavior] = {
    "animal":        Behavior(20, 0.50, GRAZER, SHY, 6, 0, 0.5, DAY),
    "giant":         Behavior(32, 0.50, HUNTER, HOSTILE, 8, 10, 0.3),
    "animal_person": Behavior(24, 0.40, NONE, NEUTRAL, 8, 0, 0.6),
    "humanoid":      Behavior(20, 0.40, NONE, HOSTILE, 8, 10, 0.6),
    "outlaw":        Behavior(30, 0.50, NONE, HOSTILE, 10, 16, 0.6),
    "monster":       Behavior(16, 0.45, HUNTER, HOSTILE, 8, 10, 0.3),
    "insect":        Behavior(16, 0.50, HUNTER, HOSTILE, 8, 10, 0.5),
    "slime":         Behavior(4, 0.15, NONE, HOSTILE, 3, 2, 0.2),
    "undead":        Behavior(10, 0.35, NONE, HOSTILE, 8, 8, 0.3, NIGHT),
    "construct":     Behavior(3, 0.25, NONE, HOSTILE, 6, 4, 0.2),
    "elemental":     Behavior(8, 0.40, NONE, HOSTILE, 6, 6, 0.2),
    "demon":         Behavior(20, 0.50, NONE, HOSTILE, 10, 20, 0.3),
    "dragon":        Behavior(48, 0.50, HUNTER, HOSTILE, 12, 24, 0.0),
}

_PREDATOR = Behavior(40, 0.55, HUNTER, NEUTRAL, 8, 0, 0.4)          # ordinary wildlife that hunts
_BEAST = Behavior(24, 0.55, HUNTER, HOSTILE, 8, 10, 0.5)            # dangerous animals: cave beasts, attack dogs
_GENTLE_GIANT = Behavior(32, 0.45, GRAZER, NEUTRAL, 6, 0, 0.5)
_PEACEFUL = Behavior(20, 0.40, NONE, NEUTRAL, 6, 0, 0.5)

_PREDATORS = ("fox lynx wolf coyote black_bear cougar grizzly_bear wolverine arctic_fox polar_bear hyena cheetah "
              "honey_badger lion dingo rattlesnake gila_monster python leopard jaguar tiger alligator "
              "saltwater_crocodile").split()

SPECIES: dict[str, Behavior] = {k: _PREDATOR for k in _PREDATORS}
SPECIES.update({k: _GENTLE_GIANT for k in ("giant_hare", "giant_moose", "giant_elephant", "giant_wild_boar")})
SPECIES.update({k: _PEACEFUL for k in ("plump_helmet_man", "gorlak", "satyr")})
SPECIES.update({
    "unicorn": Behavior(30, 0.5, GRAZER, SHY, 10, 0, 0.5),
    "pixie": Behavior(24, 0.7, NONE, SHY, 8, 0, 0.5),
    "will_o_wisp": Behavior(30, 0.8, NONE, NEUTRAL, 6, 0, 0.0),
    "vorpal_bunny": Behavior(16, 0.7, GRAZER, HOSTILE, 6, 10, 0.5),
    "creeping_coin": Behavior(2, 0.1, NONE, HOSTILE, 3, 2, 0.6),
    "bronze_colossus": Behavior(40, 0.3, NONE, HOSTILE, 12, 30, 0.0),
    "forgotten_beast": Behavior(60, 0.5, HUNTER, HOSTILE, 12, 40, 0.0),
    "roc": Behavior(96, 0.7, HUNTER, HOSTILE, 14, 30, 0.0),
    "wyvern": Behavior(72, 0.7, HUNTER, HOSTILE, 12, 24, 0.2),
    "giant_cave_spider": Behavior(10, 0.3, HUNTER, HOSTILE, 8, 6, 0.0),
    "troll": Behavior(24, 0.45, HUNTER, HOSTILE, 8, 16, 0.3),
    "vampire": Behavior(24, 0.5, NONE, HOSTILE, 10, 20, 0.0),
    "vampire_lord": Behavior(30, 0.5, NONE, HOSTILE, 12, 24, 0.0),
})
assert all(k in A.BY_KEY for k in SPECIES), [k for k in SPECIES if k not in A.BY_KEY]
assert all(c.kind in KINDS for c in A.FAUNA)

# up at night whatever their kind says
NOCTURNAL = frozenset("""wolf fox coyote lynx cougar hyena leopard jaguar tiger badger raccoon honey_badger large_rat
    barn_owl snowy_owl giant_bat giant_wolf giant_rat werewolf wererat were_bear weretiger nightwing nightstalker
    vampire vampire_lord bogeyman will_o_wisp killer_wolf ice_wolf troll giant_cave_spider huge_spider
    giant_spider""".split())
assert all(k in A.BY_KEY for k in NOCTURNAL), [k for k in NOCTURNAL if k not in A.BY_KEY]

AIR_ROAM = 2.0            # flyers cover more ground than walkers of the same kind


def behavior_of(species: str) -> Behavior:
    """The behaviour of a species: its own entry, else the default of its kind."""
    c = A.BY_KEY[species]
    b = SPECIES.get(species)
    if b is None:
        b = KINDS[c.kind]
        if c.kind == "animal" and not c.benign:
            b = _BEAST
        if c.medium == A.AIR:
            b = replace(b, roam=int(b.roam * AIR_ROAM))
        if c.medium != A.LAND and b.diet == GRAZER:
            b = replace(b, diet=NONE)                  # there is no forage in the sky or the sea (yet)
    if species in NOCTURNAL:
        b = replace(b, active=NIGHT)
    return b


# --- nature: how a creature takes to a fight, and what it does when the party runs from one ---
TIMID, NORMAL, STALKER, TERRITORIAL = "timid", "normal", "hunter", "territorial"
# timid: never follows, and runs away itself
# normal: follows if it is in good shape and the party is not
# hunter: always follows, and stays on the trail after the party has got away
# territorial: comes for whoever is in its territory (``roam`` + ``chase`` around its home) and follows to the edge of
#              it, as long as it is not badly hurt
# normal and territorial monsters this many levels below the party do not start a fight with it; 0: they all do
OVERAWED_LEVELS = 8
_NATURE_OF_KIND = {"animal": NORMAL, "giant": TERRITORIAL, "outlaw": STALKER, "demon": STALKER,
                   "slime": TERRITORIAL, "construct": TERRITORIAL, "elemental": TERRITORIAL, "dragon": TERRITORIAL}
_NATURE = {k: STALKER for k in """wolf giant_wolf ice_wolf killer_wolf goblin_wolf_rider werewolf hyena dingo cheetah
    brass_hound vampire vampire_lord nightstalker forgotten_beast""".split()}
_NATURE.update({k: TERRITORIAL for k in """troll ogre minotaur cyclops ettin giant hydra griffon wyvern roc yeti sasquatch
    giant_cave_spider sea_serpent sea_monster fire_giant frost_giant earth_giant poison_giant storm_giant blind_cave_ogre
    ogre_lord cave_troll war_troll stone_troll troll_berserker troll_king""".split()})
assert all(k in A.BY_KEY for k in _NATURE), [k for k in _NATURE if k not in A.BY_KEY]


def nature_of(species: str, kind: str = "monster") -> str:
    """timid, normal, hunter or territorial. ``kind`` is for creatures that are not in the fauna."""
    c = A.BY_KEY.get(species)
    if species in _NATURE:
        return _NATURE[species]
    if c is not None:
        b = behavior_of(species)
        if b.temper == SHY or b.temper == NEUTRAL and b.diet == GRAZER or species in ("satyr", "plump_helmet_man", "gorlak"):
            return TIMID
        if b.temper == NEUTRAL:
            return NORMAL
    return _NATURE_OF_KIND.get(c.kind if c is not None else kind, NORMAL)


def overawed(species: str, level: float, party_level: float, levels: int = OVERAWED_LEVELS) -> bool:
    """Whether a creature is so far below the party that it does not attack by itself. Hunters never are; whoever is
    attacked fights back all the same."""
    return levels > 0 and level <= party_level - levels and nature_of(species) in (NORMAL, TERRITORIAL)
