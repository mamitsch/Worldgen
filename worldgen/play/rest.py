"""Sleeping: in a bed, or out in the wild with one ear open.

As in Wizardry VI/VII, rest brings back stamina quickly, spell points over a
full night and hit points only slowly, unless a good bed helps. Time passes
hour by hour on the shared clock, so the creature simulation keeps running
while the party sleeps. Outside a safe place every hour can bring an ambush;
then the rest ends early and some of the party are still asleep when the
fight begins.

A bed at an inn includes board. Outside, a full rest takes one portion of
supplies per living member (``supplies.py``). A party without any still sleeps,
but heals slowly and only up to a part of its strength, however often it rests:
enough to walk home, not enough to go on as if nothing had happened.

Nothing here draws or asks: ``sleep`` returns a ``RestResult`` and the caller
starts the fight with ``result.encounter(party)`` if there was an ambush.
"""
from __future__ import annotations

import math
import random
from collections import Counter
from dataclasses import dataclass, field
from typing import Callable

from ..core import py_rng
from ..data.behavior import OVERAWED_LEVELS, overawed
from ..data.aspects import aspect_of
from ..data.lore import called
from ..rpg import rules as R
from ..rpg.rules import REALMS, clamp
from ..words import count as counted, plural as _plural
from . import supplies
from .clock import MINUTES_PER_HOUR, GameClock

# what a night's sleep takes away again (the same list as ``Character.rest``)
_SLEPT_OFF = (R.ASLEEP, R.AFRAID, R.NAUSEATED, R.IRRITATED, R.BLINDED, R.SILENCED, R.SLOWED, R.WEAKENED,
              R.HASTED, R.BLESSED, R.HIDDEN, R.DEFENDING, R.CHARMED)
_SPELL_EFFECTS = ("armored", "armormelt", "antimagic", "missile_shield", "berserk")
_NO_HEALING = (R.POISONED, R.DISEASED)            # wounds do not close while one of these lasts
_NIGHT_KINDS = ("undead", "demon", "slime")       # these come out after dark


@dataclass(frozen=True)
class RestRules:
    """Every tunable number of resting."""
    hours: int = 8                      # a full rest
    stamina_hours: float = 4.0          # stamina is back after this many hours
    spell_hours: float = 8.0            # a good bed (quality >= ``full_mana_quality``): all spell points back
    full_mana_quality: float = 4.0      # ... below that, mana returns per hour as in Wizardry VI/VII, see MANA_REGEN
    mana_vitality: int = 16             # this much vitality adds a point of regeneration
    hp_share: float = 0.25              # of max hit points per full rest at quality 1 (camp) ...
    hp_vit_divisor: int = 3             # ... plus vitality / this
    slept_off_after: int = 6            # hours of unbroken sleep that clear the lesser conditions
    morning: int = 7                    # inns wake their guests at this hour
    poison_minutes: int = 6             # one turn of poison wears off in this time: a trap's 40 turns in 4 hours
    max_hours: int = 12                 # nobody sleeps longer in one go
    # sleeping outside without supplies; with part of what is needed the numbers lie in between
    hungry_rate: float = 0.5            # healing and mana per hour, as a share of the usual
    hungry_hp: float = 0.5              # hit points come back only up to this share of the maximum
    hungry_sp: float = 0.25             # ... and spell points up to this share
    # ambush, percent per hour of sleep outside
    ambush_base: float = 2.0
    ambush_per_level: float = 1.0       # per monster level of the place
    ambush_max: float = 12.0
    ambush_night: float = 1.5           # multiplier in the dark
    ambush_near: float = 10.0           # added when hostile creatures are already close
    ambush_settled: float = 0.25        # multiplier inside a settlement (sleeping in the street)
    ambush_per_night: float = 40.0      # percent: the hourly chance never adds up to more than this per full rest
    ambush_pause: int = 12              # hours without another ambush after one: at most one per night
    near_radius: int = 24               # voxels: how far "close" reaches
    max_pack: int = 8                   # creatures in one ambush
    overawed_levels: int = OVERAWED_LEVELS     # raids by monsters this far below the party do not happen, unless hunters lead them; 0 = off
    pack_budget: float = 0.6            # summed monster levels of an ambush per living sleeper and danger level
    wake_base: int = 55                 # percent chance to be awake when the fight starts ...
    wake_per_speed: int = 2             # ... plus this per point of speed


# Spell points regained per hour of rest and realm (fire, water, air, earth, mental, divine), by the
# class a character started in. Wizardry VI/VII; every other class regains 1 in each realm.
MANA_REGEN = {
    "mage": (3, 3, 2, 2, 2, 3), "priest": (2, 2, 3, 3, 2, 3), "alchemist": (3, 2, 3, 3, 2, 2),
    "psionic": (2, 2, 2, 2, 4, 2), "bishop": (1, 1, 1, 1, 3, 3),
}
MANA_REGEN_RACE = {"faerie": 1, "lizardman": -1}
_REGEN_REALMS = ("fire", "water", "air", "earth", "mental", "divine")

REST_RULES = RestRules()


def fade_poison(party, before: int, now: int, rules: RestRules = REST_RULES) -> list[str]:
    """Let poison wear off while the clock goes from ``before`` to ``now`` (minutes) outside fights and dungeons,
    where rounds and steps count instead. Returns the names of those who are rid of it."""
    turns = now // rules.poison_minutes - before // rules.poison_minutes
    cured = []
    for ch in _members(party) if turns > 0 else ():
        poison = ch.conditions.get(R.POISONED)
        if poison is None or poison.turns == R.PERMANENT or not ch.alive:
            continue
        poison.turns -= turns
        if poison.turns <= 0:
            ch.cure(R.POISONED)
            cured.append(ch.name)
    return cured


def mana_regen(ch, rules: RestRules = REST_RULES) -> dict[str, int]:
    """Spell points per hour of rest in each realm (at least 1)."""
    past = getattr(ch, "past_classes", None)
    first = past[0][0] if past else getattr(ch, "cls_key", "")
    base = MANA_REGEN.get(first, (1,) * 6)
    bonus = MANA_REGEN_RACE.get(getattr(ch, "race", ""), 0)
    if hasattr(ch, "attributes") and ch.attributes.get("vit", 0) >= rules.mana_vitality:
        bonus += 1
    return {realm: max(1, base[_REGEN_REALMS.index(realm)] + bonus) if realm in _REGEN_REALMS else 1
            for realm in REALMS}


@dataclass
class Prowler:
    """A creature of an ambush that was not on the map before: species key and level."""
    species: str
    level: int
    aspect: str = ""


@dataclass
class Ambush:
    creatures: list                     # placed creatures or ``Prowler``; all have ``species`` and ``level``
    hour: int                           # hours slept before it happened
    asleep: list = field(default_factory=list)     # characters that did not wake in time
    source: str = "wandering"           # "nearby": they were on the map already; "wandering": drawn from the land

    @property
    def species(self) -> dict[str, int]:
        out: dict[str, int] = {}
        for c in self.creatures:
            out[c.species] = out.get(c.species, 0) + 1
        return out

    @property
    def names(self) -> dict[str, int]:
        """How many of each there are, by the name a player reads."""
        return dict(Counter(called(c.species, getattr(c, "aspect", "")) for c in self.creatures))

    def text(self) -> str:
        parts = [f"{n} {_plural(k) if n > 1 else k}" for k, n in self.names.items()]
        return "Ambush! " + ", ".join(parts) + (" fall" if len(self.creatures) > 1 else " falls") + " upon the camp."


def ailing(party, cures: tuple = ()) -> list[tuple]:
    """(member, condition) for everyone whom poison or disease keeps from regaining hit points in their sleep.
    ``cures``: conditions the house heals before the night, see ``services.Room``."""
    return [(m, c) for m in _members(party) if m.alive for c in _NO_HEALING if m.has(c) and c not in cures]


def ailment_text(ch, condition: str) -> str:
    """What such a condition means for a night's rest, for the log and for a warning before it."""
    return f"{ch.name} is poisoned: wounds heal only once the poison is gone." if condition == R.POISONED else \
        f"{ch.name} is {condition}: no wound heals until that is cured."


@dataclass
class RestResult:
    place: str                          # "camp" or the room key of an inn
    safe: bool
    hours: int                          # hours actually slept
    planned_hours: int
    restored: dict                      # name -> {"hp": n, "stamina": n, "spell_points": n}
    ambush: Ambush | None = None
    cost: int = 0
    portions: int = 0                   # supplies used up
    fed: float = 1.0                    # share of the supplies the sleepers needed that they had
    cured: list = field(default_factory=list)      # (name, condition) healed by the house
    log: list = field(default_factory=list)

    @property
    def remaining_hours(self) -> int:
        """Hours of the planned rest an ambush cut off. Sleeping on after the fight is undisturbed."""
        return self.planned_hours - self.hours

    @property
    def interrupted(self) -> bool:
        return self.ambush is not None

    def encounter(self, party, seed=None, rules=None, **kw):
        """The fight that follows an ambush, ready for its first round."""
        if self.ambush is None:
            raise ValueError("the rest was not interrupted")
        from ..rpg.combat import encounter_from_creatures
        seed = self.hours * 31 + len(self.ambush.creatures) if seed is None else seed
        return encounter_from_creatures(party, self.ambush.creatures, seed=seed, rules=rules, **kw)

    def to_dict(self) -> dict:
        return {"place": self.place, "safe": self.safe, "hours": self.hours, "planned_hours": self.planned_hours,
                "restored": self.restored, "cost": self.cost, "portions": self.portions, "fed": self.fed, "cured": [list(c) for c in self.cured],
                "interrupted": self.interrupted, "log": list(self.log),
                "ambush": None if self.ambush is None else {
                    "hour": self.ambush.hour, "source": self.ambush.source, "species": self.ambush.species,
                    "asleep": [c.name for c in self.ambush.asleep]}}


# ------------------------------------------------------------------ ambush
def ambush_chance(danger: float, night: bool = False, near: bool = False, settled: bool = False,
                  rules: RestRules = REST_RULES) -> float:
    """Percent chance per hour that something finds a party sleeping outside.

    ``danger`` is the monster level of the place (``area.level_map`` under the party).
    """
    p = clamp(rules.ambush_base + rules.ambush_per_level * max(0.0, float(danger)), 0.0, rules.ambush_max)
    if night:
        p *= rules.ambush_night
    if near:
        p += rules.ambush_near
    if settled:
        p *= rules.ambush_settled
    return round(p, 2)


def hourly_cap(hours: int, rules: RestRules = REST_RULES) -> float:
    """Percent per hour at which a rest of ``hours`` is ambushed with ``ambush_per_night`` percent."""
    return 100.0 * (1.0 - (1.0 - rules.ambush_per_night / 100.0) ** (1.0 / max(hours, rules.hours)))


def _is_hostile(creature) -> bool:
    from ..data import fauna
    species = fauna.BY_KEY.get(getattr(creature, "species", ""))
    if getattr(creature, "follows", False):
        return True
    return species is None or not species.benign


def pack_budget(danger: float, sleepers: int, rules: RestRules = REST_RULES) -> float:
    """Summed monster levels an ambush may have: it grows with the place and with the party.

    The fauna of a level 1 cell still knows packs of six; a raid on a camp is only the
    few of them that stumble on it, so a new party in the start cell meets one or two.
    """
    return max(1.0, float(danger)) * max(1, sleepers) * rules.pack_budget


def _within_budget(creatures: list, budget: float, rules: RestRules) -> list:
    """The first creatures whose levels fit the budget; always at least one."""
    out, total = [], 0.0
    for c in creatures[: rules.max_pack]:
        level = max(1, int(getattr(c, "level", 1) or 1))
        if out and total + level > budget:
            break
        out.append(c)
        total += level
    return out


def wandering_pack(world, tile: tuple[int, int], danger: float, night: bool, rng: random.Random,
                   rules: RestRules = REST_RULES, sleepers: int = 6, party_level: float = 0.0) -> list[Prowler]:
    """Draw an ambush from the creatures that live in a world tile at this level.

    Nobody comes (an empty list) if the draw falls on a pack that is overawed by a party of ``party_level``."""
    from ..data import fauna
    from ..stages.danger import HEADS, heads_of
    from ..stages.fauna import individual_level, pack_heads
    pool = []
    for key, share in world.fauna(tile[0], tile[1], level=max(1.0, float(danger))).get("land", []):
        species = fauna.BY_KEY[key]
        if species.benign:
            continue
        pool.append((species, share * (3.0 if night and species.kind in _NIGHT_KINDS else 1.0)))
    if not pool:
        return []
    u = rng.random() * sum(w for _, w in pool)
    species = pool[-1][0]
    for s, w in pool:
        u -= w
        if u <= 0:
            species = s
            break
    lo, hi = species.group
    cfg = getattr(world, "config", None)                  # None: a dungeon stands in for the world, its floors set the numbers
    count = clamp(pack_heads(cfg, species, rng.randint(lo, hi), danger, rng.random()), 1, rules.max_pack)
    more = max(1.0, heads_of(danger) / HEADS[0]) if cfg is not None and cfg.danger_zones else 1.0
    level = individual_level(cfg, species, danger)
    if cfg is not None and overawed(species.key, level, party_level, rules.overawed_levels):
        return []                                         # in a dungeon there is nowhere to keep away to
    aspect = aspect_of(cfg.seed, f"wanderers:{tile[0]},{tile[1]}:{count}", species.key, level) if cfg is not None else ""
    pack = [Prowler(species.key, level, aspect) for _ in range(count)]
    return _within_budget(pack, more * pack_budget(danger, sleepers, rules), rules)


def _nearby_pack(creatures: list, rules: RestRules) -> list:
    """The pack of the nearest hostile creature (the caller lists nearest first)."""
    hostile = [c for c in creatures if _is_hostile(c)]
    if not hostile:
        return []
    lead = hostile[0]
    group = getattr(lead, "group", "")
    pack = [c for c in hostile if c is lead or (group and getattr(c, "group", "") == group)]
    return pack[: rules.max_pack]


# ------------------------------------------------------------- restoration
class _Sleeper:
    """Restores one character a little every hour without losing fractions."""

    def __init__(self, ch, quality: float, rules: RestRules, fed: float = 1.0):
        self.ch = ch
        self.hp0, self.st0 = ch.hp, ch.stamina
        self.healing = 0                    # hours slept free of poison and disease: only these close wounds
        self.sp0 = {r: ch.sp[r][0] for r in REALMS} if hasattr(ch, "sp") else {}
        vit = ch.attr("vit") if hasattr(ch, "attributes") else 10
        full = max(1.0, ch.max_hp * rules.hp_share + vit / rules.hp_vit_divisor) * quality
        self.hp_rate = full / rules.hours
        self.st_rate = ch.max_stamina / rules.stamina_hours
        if quality >= rules.full_mana_quality:
            self.sp_rate = {r: ch.sp[r][1] / rules.spell_hours for r in self.sp0}
        else:
            regen = mana_regen(ch, rules)
            self.sp_rate = {r: float(regen[r]) for r in self.sp0}
        rate = rules.hungry_rate + (1.0 - rules.hungry_rate) * fed
        self.hp_rate *= rate
        self.sp_rate = {r: v * rate for r, v in self.sp_rate.items()}
        self.hp_top = math.ceil(ch.max_hp * (rules.hungry_hp + (1.0 - rules.hungry_hp) * fed))
        self.sp_top = {r: math.ceil(ch.sp[r][1] * (rules.hungry_sp + (1.0 - rules.hungry_sp) * fed)) for r in self.sp0}

    def hour(self, n: int) -> None:
        ch = self.ch
        if not ch.alive:
            return
        ch.stamina = min(ch.max_stamina, max(ch.stamina, self.st0 + int(self.st_rate * n + 0.999)))
        for realm, rate in self.sp_rate.items():
            ch.sp[realm][0] = max(ch.sp[realm][0], min(self.sp_top[realm], self.sp0[realm] + int(rate * n + 0.999)))
        if not any(ch.has(c) for c in _NO_HEALING):
            self.healing += 1
            ch.hp = max(ch.hp, min(self.hp_top, self.hp0 + int(self.hp_rate * self.healing + 0.999)))

    def gained(self) -> dict:
        ch = self.ch
        return {"hp": ch.hp - self.hp0, "stamina": ch.stamina - self.st0,
                "spell_points": sum(ch.sp[r][0] - v for r, v in self.sp0.items())}


def _sleep_off(ch) -> None:
    for cond in _SLEPT_OFF + _SPELL_EFFECTS:
        ch.conditions.pop(cond, None)
    for cond in [c for c in ch.conditions if c.startswith("ward:")]:
        del ch.conditions[cond]


def _supper(party, clock: GameClock, hours: int, eaters: int, rules: RestRules) -> tuple[int, float]:
    """Use up the supplies for a rest of ``hours``: (portions, share of the need that was there).

    What an interrupted rest left over (``clock.fed_hours``) is used first. A nap takes its share of a portion."""
    owed = min(float(hours), clock.fed_hours)
    due = math.ceil(eaters * (hours - owed) / max(hours, rules.hours) - 1e-9)
    eaten = supplies.eat(party, due)
    clock.fed_hours -= owed
    return eaten, (owed + (hours - owed) * (eaten / due if due else 1.0)) / hours


def mean_level(party) -> float:
    """Mean level of the living, 0 without any."""
    levels = [m.level for m in _members(party) if m.alive]
    return sum(levels) / len(levels) if levels else 0.0


def _members(party) -> list:
    return list(party.members if hasattr(party, "members") else party)


def sleep(party, clock: GameClock, hours: int | None = None, *, safe: bool = False, quality: float = 1.0,
          danger: float = 1.0, world=None, tile: tuple[int, int] | None = None, settled: bool = False,
          hostiles_near: Callable[[int], list] | None = None, rng: random.Random | None = None,
          sim=None, position: tuple[int, int] | None = None,
          place: str = "camp", supplied: bool = True, rules: RestRules = REST_RULES) -> RestResult:
    """Let the party sleep for ``hours`` (default: a full rest) and advance the clock.

    ``safe``           no ambush can happen (an inn).
    ``supplied``       the sleepers need no supplies of their own (``camp`` says False).
    ``quality``        multiplier on healing: 1 is a camp, 4 heals fully in a night.
    ``danger``         monster level of the place, drives the ambush chance.
    ``world, tile``    where the party sleeps (world tile); used to draw wandering monsters.
    ``settled``        sleeping in a settlement without paying for a bed: much safer than the wild.
    ``hostiles_near``  ``f(radius) -> creatures``, nearest first: hostile creatures already on
                       the map (objects with ``species``, ``level`` and optionally ``group``).
    ``sim, position``  shortcut for the above with the life simulation (``worldgen.sim.LifeSim``):
                       ``position`` is the party's voxel column (gx, gy). The simulation is told
                       where the party lies and asked for the hostile creatures around it. It
                       still has to be subscribed to the clock by whoever created it.
    """
    if sim is not None and position is not None and not safe:
        gx, gy = position[0], position[1]
        if hasattr(sim, "set_actors"):
            sim.set_actors([(gx, gy, 0)])
        if hostiles_near is None:
            def hostiles_near(radius, _sim=sim):
                return _sim.hostiles_near(gx, gy, radius)
    planned = clamp(int(hours if hours is not None else rules.hours), 1, rules.max_hours)
    members = _members(party)
    rng = rng or py_rng("rest", clock.minutes, len(members), sum(m.hp for m in members))
    living = [m for m in members if m.alive]

    def on_the_trail() -> list:
        return [] if safe or not hasattr(sim, "followers") else [f for f in sim.followers() if f.distance <= rules.near_radius]
    hunters = on_the_trail()
    if hunters:                             # they are there before anybody has eaten or lies down
        result = RestResult(place, safe, 0, planned, {})
        result.ambush = Ambush(hunters[0].creatures[: rules.max_pack], 0, source="followers")
        result.log += ["Nobody gets to sleep: the pack on the trail of the party finds the camp.", result.ambush.text()]
        return result
    portions, fed = (0, 1.0) if supplied or not living else _supper(party, clock, planned, len(living), rules)
    sleepers = [_Sleeper(m, quality, rules, fed) for m in living]
    result = RestResult(place, safe, 0, planned, {}, portions=portions, fed=round(fed, 3))
    if not supplied:
        left = supplies.portions(party)
        if portions:
            result.log.append(f"The party uses {counted(portions, 'portion')} of supplies, {left or 'none'} left.")
        if fed < 0.999:
            result.log.append(("Too few supplies" if fed > 0 else "No supplies") + ": hungry and cold, the party can recover only in part.")
    for n in range(1, planned + 1):
        hunters = on_the_trail()
        if hunters:                         # whoever is on the trail finds the camp, all of the pack
            result.ambush = Ambush(hunters[0].creatures[: rules.max_pack], n - 1, source="followers")
            break
        if not safe and not clock.is_quiet:
            near = [c for c in (hostiles_near(rules.near_radius) if hostiles_near else [])
                    if _is_hostile(c) and getattr(c, "awake", True)]
            chance = ambush_chance(danger, clock.is_dark, bool(near), settled, rules)
            chance = min(chance, hourly_cap(planned, rules))
            if rng.random() * 100 < chance:
                awake = sum(1 for m in members if m.alive)
                pack = _within_budget(_nearby_pack(near, rules), pack_budget(danger, awake, rules), rules)
                source = "nearby"
                if not pack and world is not None and tile is not None:
                    pack = wandering_pack(world, tile, danger, clock.is_dark, rng, rules, awake, mean_level(members))
                    source = "wandering"
                if pack:
                    result.ambush = Ambush(list(pack), n - 1, source=source)
                    clock.keep_quiet(rules.ambush_pause)
                    break
        before = clock.minutes
        clock.advance(MINUTES_PER_HOUR)
        result.hours = n
        for s in sleepers:
            s.hour(n)                       # an hour that begins with poison heals nothing
        cured = fade_poison(living, before, clock.minutes, rules)
        if cured:
            result.log.append(f"The poison has left {', '.join(cured)}.")
    if result.ambush is None and result.hours >= rules.slept_off_after:
        for s in sleepers:
            _sleep_off(s.ch)
        for ch in [*getattr(party, "pouch", ()), *getattr(party, "waiting", ())]:       # elsewhere the night is just as long
            ch.rest()
    result.restored = {s.ch.name: s.gained() for s in sleepers}
    if result.ambush is not None:
        if not supplied:
            clock.fed_hours += fed * (planned - result.hours)
        for s in sleepers:
            ch = s.ch
            spd = ch.attr("spd") if hasattr(ch, "attributes") else 10
            ch.conditions.pop(R.ASLEEP, None)
            if rng.randint(1, 100) > clamp(rules.wake_base + rules.wake_per_speed * spd, 20, 95):
                if ch.add_condition(R.ASLEEP, rng.randint(1, 3)):
                    result.ambush.asleep.append(ch)
        result.log.append(f"After {counted(result.hours, 'hour')} of sleep the watch cries out.")
        result.log.append(result.ambush.text())
        if result.ambush.asleep:
            result.log.append(", ".join(c.name for c in result.ambush.asleep) + " still asleep.")
    else:
        hp = sum(g["hp"] for g in result.restored.values())
        sp = sum(g["spell_points"] for g in result.restored.values())
        result.log.append(f"The party sleeps for {counted(result.hours, 'hour')} and wakes at "
                          f"{clock.hour:02d}:{clock.minute:02d} on day {clock.day} "
                          f"({hp} hit points and {sp} spell points restored).")
        result.log += [ailment_text(m, c) for m, c in ailing(party) if m.hp < m.max_hp]
    return result


def camp(party, clock: GameClock, hours: int | None = None, **kw) -> RestResult:
    """Sleep outside. See ``sleep``; pass ``danger``, ``world`` and ``tile`` (and ``hostiles_near``)."""
    kw.setdefault("safe", False)
    kw.setdefault("place", "camp")
    kw.setdefault("supplied", False)
    return sleep(party, clock, hours, **kw)
