"""The guards of a settlement, and what the place thinks of a party that leads monsters to it.

Where people live behind a common wall or around a common well, somebody keeps watch. A pack that follows the party into
such a place is met by its guards:

* **Squads of five.** A village has one, a town two, a city three, a capital four. They come one after the other: when a
  squad is beaten, the next one takes over, and the monsters keep the wounds they have.
* **Their level** follows from the place: the monster level of the land around it, plus something for its size.
* **Reputation**, from -100 to 100. Every guard who dies and every one who is badly wounded lowers it, because the party
  has brought the monsters. Far down, inns, shops, temples and masters serve the party no longer. The quest board stays
  open: whoever works for the place earns its trust back, and with the weeks anger fades.
* **Birth counts, too.** Every place thinks something of a people before it has met anybody (``data.relations``): its own
  are welcome, elves and dwarves hate each other, half peoples are looked down on everywhere. The reputation of a party
  starts from the average of its members. In the quarter of the half peoples it is the other way round.
* **Prices** of inns and shops follow the reputation.
* **Losses last.** Fallen guards are replaced one by one, over days. Until then the next pack meets fewer of them.

Strongholds have guards, too. Their reputation is the standing that ``Strongholds`` keeps, so there is only one.

    guards = Guards(world, clock, keeps)
    clash = guards.meet(site_id, creatures)         # the pack is in town: None if nobody is left to stand against it
    for c in clash.slain: sim.remove(c.uid)
    for line in clash.log: ...                      # what there is to tell
    guards.admit(site_id)                           # raises ``ShopError`` if the place does not serve the party
    guards.helped(site_id)                          # after a quest for the place
"""
from __future__ import annotations

from collections import Counter
from dataclasses import asdict, dataclass, field

from ..core import mix, py_rng
from ..data.lore import called
from ..data.relations import halves_of, quarter_name, regard, regard_in_quarter
from ..words import count
from .clock import MINUTES_PER_DAY, GameClock
from .services import CITY, TOWN, VILLAGE, settlement_tier
from .shops import ShopError


@dataclass(frozen=True)
class GuardRules:
    """Every tunable number."""
    squad: int = 5
    squads: tuple[tuple[int, int], ...] = ((VILLAGE, 1), (TOWN, 2), (CITY, 3))      # by the tier of the place
    capital: int = 1                        # squads more in the capital of a realm
    levels: tuple[tuple[int, int], ...] = ((VILLAGE, 1), (TOWN, 3), (CITY, 5))      # above the monsters of the land
    toughness: float = 1.2                  # see ``MonsterTemplate.derive``: trained, armoured people
    rounds: int = 40                        # a squad that has not won by then is relieved
    badly: float = 1 / 3                    # share of hit points below which a guard counts as badly wounded
    killed: int = -6                        # reputation for every guard who dies ...
    wounded: int = -2                       # ... for every one who is badly wounded ...
    overrun: int = -10                      # ... and when the monsters beat all of them
    helped: int = 10                        # for a quest done for the place
    forgets_per_day: float = 1.0            # by which a bad reputation gets better
    closed: int = -50                       # at this reputation and below nobody serves the party
    recruits_per_day: float = 2.0           # guards who take the place of the fallen
    price_per_point: float = 0.005          # what inns and shops ask more for each point of reputation below 0, less above it ...
    cheapest: float = 0.9                   # ... down to this


GUARD_RULES = GuardRules()


@dataclass
class Watch:
    """What the party has to do with the guards of one place."""
    site: int
    standing: float = 0.0                   # not used for a stronghold
    missing: float = 0.0                    # fallen guards who have not been replaced yet
    seen: int = 0                           # minute up to which time has been worked out
    clashes: int = 0


@dataclass
class Clash:
    """One fight of the guards against a pack."""
    site: int
    level: int                              # of the guards
    guards: int                             # how many stood ready
    squads: int = 0                         # squads that had to fight
    killed: int = 0
    wounded: int = 0                        # badly
    won: bool = False
    slain: list = field(default_factory=list)       # creatures that died ...
    fled: list = field(default_factory=list)        # ... ran away ...
    left: list = field(default_factory=list)        # ... or still stand
    hurt: dict[int, float] = field(default_factory=dict)      # uid -> share of its hit points a survivor has lost
    change: int = 0                         # of the reputation
    log: list[str] = field(default_factory=list)


def word(standing: float) -> str:
    return "turned away" if standing <= GUARD_RULES.closed else "distrusted" if standing < 0 else \
        "trusted" if standing > 0 else "unknown"


class Guards:
    """The guards of all places of one game."""

    def __init__(self, world, clock: GameClock | None = None, keeps=None, rules: GuardRules = GUARD_RULES, party=None):
        """``party``: () -> the characters whose reputation it is; without them only deeds count."""
        self.world, self.clock, self.keeps, self.rules = world, clock or GameClock(), keeps, rules
        self.party = party or (lambda: ())
        self.watches: dict[int, Watch] = {}               # only places where something has happened
        if keeps is not None:
            keeps.regard = self.regard

    # -------------------------------------------------------------- facts ----
    def _keep(self, site: int) -> bool:
        return self.keeps is not None and site in self.keeps.sites

    def full(self, site: int) -> int:
        """How many guards the place keeps in good times. Farms, mines and ruins have none."""
        s = self.world.sites[site]
        squads = dict(self.rules.squads).get(settlement_tier(s), 0)
        return self.rules.squad * (squads + self.rules.capital * (squads > 0 and s.kind == "capital"))

    def level(self, site: int) -> int:
        s = self.world.sites[site]
        more = dict(self.rules.levels).get(settlement_tier(s), 0)
        return max(1, round(float(self.world.fields["wild_level"][s.y, s.x])) + more)

    def ready(self, site: int) -> int:
        """How many guards stand ready now."""
        if self._keep(site) and self.keeps.can_fight(site):
            return 0                                      # under attack or fallen: nobody is free for this
        w = self._now(site)
        return max(0, self.full(site) - round(w.missing if w is not None else 0))

    def peoples(self, site: int, quarter: bool = False) -> dict[str, int]:
        """What the place, or the quarter of its half peoples, thinks of each people in the party."""
        s = self.world.sites[site]
        host = next(iter(s.residents), s.race)
        return {m.race: regard_in_quarter(m.race) if quarter else regard(host, m.race, s.quarter) for m in self.party()}

    def regard(self, site: int, quarter: bool = False) -> int:
        """The reputation the party has by birth: the average of its members."""
        of, races = self.peoples(site, quarter), [m.race for m in self.party()]
        return round(sum(of[r] for r in races) / len(races)) if races else 0

    def standing(self, site: int, quarter: bool = False) -> int:
        if self._keep(site):
            return self.keeps.standing(site)
        w = self._now(site)
        return max(-100, min(100, round(w.standing if w is not None else 0) + self.regard(site, quarter)))

    def prices(self, site: int, quarter: bool = False) -> float:
        """Factor on what inns and shops ask."""
        return max(self.rules.cheapest, 1.0 - self.rules.price_per_point * self.standing(site, quarter))

    def refusal(self, site: int, quarter: bool = False) -> str | None:
        """Why nobody serves the party here, or None."""
        if self._keep(site):
            return self.keeps.refusal(site)
        if self.standing(site, quarter) > self.rules.closed:
            return None
        if quarter:
            return f"The {quarter_name(self.world.sites[site])} wants nothing to do with those who led monsters to it."
        return f"{self.world.sites[site].name} does not serve those who led monsters to it. Work from the mission hall or time may mend that."

    def admit(self, site: int, quarter: bool = False) -> None:
        """Raises ``ShopError`` if the party gets no service here."""
        why = self.refusal(site, quarter)
        if why is not None:
            raise ShopError(why)

    def report(self, site: int) -> dict:
        """All there is to say about the guards of a place, for a user interface."""
        full, ready, standing = self.full(site), self.ready(site), self.standing(site)
        squads = -(-ready // self.rules.squad)
        s = self.world.sites[site]
        quarter = {"name": quarter_name(s), "people": sum(halves_of(s).values()), "low": s.quarter == "low",
                   "standing": self.standing(site, True), "peoples": self.peoples(site, True),
                   "refusal": self.refusal(site, True)} if s.quarter else None
        return {"site": site, "guards": ready, "full": full, "level": self.level(site), "standing": standing,
                "word": word(standing), "refusal": self.refusal(site),
                "peoples": self.peoples(site), "birth": self.regard(site), "prices": self.prices(site), "quarter": quarter,
                "text": "No guards." if not full else "No guards are left." if not ready else
                        f"{count(ready, 'guard')} of level {self.level(site)} in {count(squads, 'squad')}."}

    # ------------------------------------------------------- what happens ----
    def _now(self, site: int) -> Watch | None:
        """The record of a place, with the time since the last look worked in."""
        w = self.watches.get(site)
        if w is not None and self.clock.minutes > w.seen:
            days = (self.clock.minutes - w.seen) / MINUTES_PER_DAY
            w.seen = self.clock.minutes
            w.missing = max(0.0, w.missing - days * self.rules.recruits_per_day)
            if w.standing < 0:
                w.standing = min(0.0, w.standing + days * self.rules.forgets_per_day)
        return w

    def _record(self, site: int) -> Watch:
        return self._now(site) or self.watches.setdefault(site, Watch(site, seen=self.clock.minutes))

    def change(self, site: int, by: int) -> None:
        """The party has made itself better or worse liked."""
        if self._keep(site):
            self.keeps.change_standing(site, by)
        else:
            w = self._record(site)
            w.standing = max(-100.0, min(100.0, w.standing + by))

    def helped(self, site: int) -> None:
        """The party has done a quest for the place."""
        if not self._keep(site) and self.full(site):
            self.change(site, self.rules.helped)

    def meet(self, site: int, creatures: list, dark: bool | None = None) -> Clash | None:
        """The guards attack a pack that has followed the party. The fight is played to its end at once."""
        from ..rpg.monsters import MonsterTemplate        # it imports this package
        from ..rpg.skirmish import Skirmish, spawn_creatures

        r, ready, level = self.rules, self.ready(site), self.level(site)
        if not ready or not creatures:
            return None
        name, w = self.world.sites[site].name, self._record(site)
        w.clashes += 1
        key = mix(self.world.config.seed, "guards", site, w.clashes, self.clock.minutes)
        rng = py_rng(key)
        dark = self.clock.is_dark if dark is None else dark
        foes = spawn_creatures(creatures, key & 0x7FFFFFFF)    # [(monster, creature)]
        template = MonsterTemplate.derive("guard", level, ("humanoid",), name="Guard", group=(r.squad, r.squad), toughness=r.toughness)
        clash = Clash(site, level, ready)
        kinds = Counter(called(c.species, getattr(c, "aspect", "")) for c in creatures)
        first = min(r.squad, ready)
        clash.log.append(f"{', '.join(count(n, k) for k, n in kinds.items())} followed the party into {name}. "
                         + (f"A squad of {first} guards of level {level} attacks." if first > 1 else f"The last guard, level {level}, attacks."))
        while ready > 0 and any(m.in_fight for m, _ in foes):
            squad = template.spawn_group(rng, min(r.squad, ready))
            ready -= len(squad)
            clash.squads += 1
            groups: dict[str, list] = {}
            for m, _ in foes:
                if m.in_fight:
                    groups.setdefault(m.template.key, []).append(m)
            Skirmish(squad, list(groups.values()), seed=mix(key, clash.squads), dark=dark).run(r.rounds)
            dead = sum(not g.alive for g in squad)
            clash.killed += dead
            clash.wounded += sum(g.alive and g.hp < g.max_hp * r.badly for g in squad)
        for m, c in foes:
            if m.alive:
                clash.hurt[c.uid] = 1 - m.hp / m.max_hp
            (clash.slain if not m.alive else clash.fled if m.fled else clash.left).append(c)
        clash.won = not clash.left
        w.missing += clash.killed
        clash.change = clash.killed * r.killed + clash.wounded * r.wounded + (0 if clash.won else r.overrun)
        hurt = [f"{count(n, 'guard')} {'is' if n == 1 else 'are'} {how}"
                for n, how in ((clash.killed, "dead"), (clash.wounded, "badly wounded")) if n]
        end = f"{'The monsters are beaten' if not clash.fled else 'The monsters are beaten or have run'}" if clash.won else \
            f"The guards are beaten, and {count(len(clash.left), 'monster')} {'is' if len(clash.left) == 1 else 'are'} still after the party"
        clash.log.append(f"{end}: {', '.join(hurt)}." if hurt else f"{end}. No guard is badly hurt.")
        if clash.change:
            before = self.refusal(site)
            self.change(site, clash.change)
            clash.log.append(f"{name} blames the party for it. The party's reputation there falls to {self.standing(site)}."
                             + (" Nobody there serves it now." if before is None and self.refusal(site) else ""))
        return clash

    # --------------------------------------------------------------- save ----
    def to_dict(self) -> dict:
        return {"watches": [asdict(w) for w in self.watches.values()]}

    def load(self, data: dict) -> None:
        self.watches = {d["site"]: Watch(**d) for d in data.get("watches", [])}
