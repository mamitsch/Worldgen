"""Grandmaster trainers: which city teaches which skill.

    who = trainers(world)                 # {settlement id: ("sword", "bow", ...)}
    services.school.teach(party, hero, "sword")

Everything follows from the world seed. Peoples teach what suits them, and the distribution makes sure
that every skill has a trainer in every world, in at least two places where there are two.
"""
from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass

from ..core import mix, py_rng
from ..rpg.skills import SKILL_BY_KEY, SKILLS
from ..rpg.tiers import TIERS
from ..words import a
from .shops import Receipt, ShopError, pay, shares_text, total_gold

FEE = 1000                          # gold for a Grandmaster lesson, on top of the skill points
MIN_COPIES = 2                      # places that teach a skill, where the world has them
SKILLS_PER_CITY = 5                 # about this many in a world with many cities

# what the gods of a people stand for says what its masters are good at
_SPHERES = {
    "sword": ("war", "law"), "axe": ("forge", "earth"), "mace_flail": ("law", "death"), "pole_staff": ("war", "nature"),
    "wand_dagger": ("trickery", "night"), "throwing": ("hunt", "sea"), "sling": ("harvest", "hunt"),
    "bow": ("hunt", "nature"), "shield": ("war", "law"), "hands_feet": ("moon", "sky"), "scouting": ("hunt", "nature"),
    "music": ("dreams", "harvest"), "oratory": ("sun", "law"), "legerdemain": ("trickery", "trade"),
    "skulduggery": ("trickery", "machines"), "ninjutsu": ("night", "moon"), "swimming": ("sea", "harvest"),
    "climbing": ("earth", "sky"), "artifacts": ("machines", "knowledge"), "mythology": ("knowledge", "death"),
    "mapping": ("trade", "stars"), "scribe": ("knowledge", "stars"), "diplomacy": ("trade", "law"),
    "fire_magic": ("sun", "forge"), "water_magic": ("sea", "healing"), "air_magic": ("sky", "nature"),
    "earth_magic": ("earth", "nature"), "mental_magic": ("dreams", "moon"), "divine_magic": ("sun", "healing"), "kirijutsu": ("death", "night"), "firearms": ("machines", "forge"),
    "reflexion": ("sky", "moon"), "snake_speed": ("sky", "sea"), "eagle_eye": ("hunt", "stars"),
    "power_strike": ("forge", "war"), "mind_control": ("dreams", "stars"),
    "mining": ("earth", "forge"), "herbalism": ("nature", "healing"), "smithing": ("forge", "earth"),
    "leatherworking": ("hunt", "trade"), "brewing": ("healing", "machines"), "enchanting": ("stars", "moon"),
}


def trainers(world) -> dict[int, tuple[str, ...]]:
    """Which settlement teaches which skills. Cities teach; a world with too few of them asks its towns
    and then its villages. Worked out once per world."""
    known = getattr(world, "_trainers", None)
    if known is not None:
        return known
    from ..data.cultures import CULTURES
    from .services import settlement_tier
    places = [(settlement_tier(s), s) for s in getattr(world, "sites", ())
              if getattr(s, "kind", "") != "stronghold"]          # soldiers, no masters
    homes = []
    for tier in (3, 2, 1):
        if len(homes) < MIN_COPIES:
            homes += [s for t, s in places if t == tier]
    out: dict[int, tuple[str, ...]] = {}
    if homes:
        spheres = {c.race: set(c.spheres) for c in CULTURES}
        rng = py_rng(mix(world.config.seed, "trainers"))
        load: dict[int, list[str]] = defaultdict(list)
        keys = [s.key for s in SKILLS]
        rng.shuffle(keys)
        copies = min(len(homes), max(MIN_COPIES, round(len(homes) * SKILLS_PER_CITY / len(keys))))
        for key in keys:
            # a people that knows the craft is worth two lessons of extra work, no city gets them all
            rank = sorted(homes, key=lambda s: (len(load[s.id]) - 2 * len(spheres.get(s.race, set()) & set(_SPHERES[key]))
                                                + rng.random()))
            for s in rank[:copies]:
                load[s.id].append(key)
        out = {sid: tuple(sorted(v, key=lambda k: SKILL_BY_KEY[k].name)) for sid, v in load.items()}
    try:
        world._trainers = out
    except AttributeError:
        pass
    return out


def teachers_of(world, skill: str, tile: tuple[int, int] | None = None) -> list:
    """The settlements that teach a skill, nearest to the world tile first."""
    found = [world.sites[sid] for sid, skills in trainers(world).items() if skill in skills]
    if tile is None:
        return found
    cfg = world.config

    def distance(s) -> int:
        dx = abs(s.x - tile[0])
        dx = min(dx, cfg.width - dx) if cfg.wrap_x else dx
        return dx * dx + (s.y - tile[1]) ** 2
    return sorted(found, key=distance)


@dataclass
class School:
    """The masters of a settlement. They have no house of their own: one asks for them in town."""
    id: str
    name: str
    skills: tuple[str, ...]
    settlement: object = None
    fee: int = FEE
    terms: object = None                # function(school) -> (factor on prices, ...), see ``reputation``

    def price(self) -> int:
        return self.fee if self.terms is None else math.ceil(self.fee * self.terms(self)[0] - 1e-9)

    def listing(self, party, ch) -> list[dict]:
        """What is taught here and what ``ch`` still lacks for it; ``obstacle`` None: the lesson can begin."""
        gold = total_gold(party)
        rows = []
        for key in self.skills:
            t = ch.next_tier(key)
            why = ch.tier_obstacle(key, trainer=True) if ch.may_learn(key) else f"not for {a(ch.cls.name)}"
            if why is None and t is not None and not t.trainer:
                why = "beyond any trainer" if t.insight else "needs no trainer yet"
            rows.append({"key": key, "name": SKILL_BY_KEY[key].name, "price": self.price(), "affordable": self.price() <= gold,
                         "points": ch.tier_price(key), "tier": t.name if t else TIERS[-1].name, "obstacle": why})
        return rows

    def teach(self, party, ch, skill: str) -> Receipt:
        """The lesson that opens the tier practice alone cannot. Costs gold and skill points."""
        if skill not in self.skills:
            raise ShopError(f"Nobody here teaches {SKILL_BY_KEY[skill].name}.")
        row = next(r for r in self.listing(party, ch) if r["key"] == skill)
        if row["obstacle"]:
            raise ShopError(f"{ch.name}, {row['name']}: {row['obstacle']}.")
        if not row["affordable"]:
            raise ShopError(f"The lesson costs {row['price']} gold; the party has {total_gold(party)}.")
        shares = pay(party, row["price"], ch)
        tier = ch.open_tier(skill, trainer=True)
        return Receipt("service", "lesson", f"{tier.name} lesson", 1, row["price"], ch.name,
                       f"{ch.name} becomes {a(tier.name)} of {row['name']} for {row['price']} gold{shares_text(shares, ch.name)}.",
                       shares)
