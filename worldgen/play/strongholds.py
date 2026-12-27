"""Life at the strongholds: who may use them, what that costs, and the hosts that come for them.

The garrison of a stronghold holds land that no realm can tame. It opens its inn, its shops and its temple to a party,
but not for gold alone:

* **Pressure.** Monsters gather in the land around it, a little every day. Packs beaten nearby, on the ground or in a
  dungeon, thin them out. Where nobody does, a host gathers and an **assault** is announced, two days ahead.
* **The pledge.** Whoever sleeps, trades or heals in a stronghold owes it a defence, for a week from the last
  time. If an assault is announced in that week, defending it is a duty (a quest that cannot be declined).
* **The siege.** When the host arrives, the services close. Within a day the party has to come and beat it, wave by
  wave; the last wave is led by a warlord. Between two waves the healers patch it up, and only a short time passes.
* **Standing**, from -100 to 100. A defence raises it, a broken pledge lowers it far more. A party in bad standing is
  turned away; it earns its way back by clearing the land or by coming to the next defence.
* **The fall.** A garrison left alone throws back one assault, not two in a row. A fallen stronghold is held by the host:
  the party can **retake** it, or the realm does so after a month.

A stronghold leads this life from the moment the party first comes near it. The waystone is never closed: it belongs to nobody.

    keeps = Strongholds(world, clock, quests)       # quests: a ``QuestBook`` or None
    keeps.arrive(tile)                              # after every step into another tile
    keeps.admit(site_id)                            # raises ``ShopError`` with the reason if the gates are closed
    keeps.used(site_id)                             # after a service: the pledge
    keeps.beaten(tile, "land")                      # after a won fight: "land", "dungeon" or "boss"
    if keeps.can_fight(site_id):
        fight = keeps.wave(site_id, party)          # an ``Encounter``; fight it, then
        keeps.after_wave(site_id, party, fight.winner == "party")
    for line in keeps.news(): ...                   # what there is to tell
"""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass

from ..core import mix, py_rng, wrap_delta
from ..rpg.beasts import heroes
from ..stages.danger import level_of
from ..stages.strongholds import strongholds
from ..words import count
from .clock import MINUTES_PER_DAY, MINUTES_PER_HOUR, GameClock
from .shops import ShopError
from .standing import word

CALM, WARNED, SIEGE, FALLEN = "calm", "warned", "siege", "fallen"


@dataclass(frozen=True)
class StrongholdRules:
    """Every tunable number."""
    reach: float = 3.0                      # tiles around a stronghold that count as its land
    per_day: float = 8.0                    # pressure that gathers in a day; at 100 a host marches
    first: tuple[int, int] = (35, 65)       # pressure when the party first comes near
    beaten: tuple[tuple[str, float], ...] = (("land", 6.0), ("dungeon", 1.0), ("boss", 15.0))    # taken off per won fight
    warning_hours: int = 48                 # from the news of a host to its arrival
    siege_hours: int = 24                   # from its arrival until the garrison has to do without the party
    respite_minutes: int = 120              # the next wave does not wait longer than this
    pledge_days: int = 7                    # how long a service binds the party
    waves: tuple[tuple[int, int], ...] = ((8, 5), (6, 4), (1, 3))       # from this danger tier up: number of waves
    respite: float = 0.35                   # share of hit points and stamina, and ...
    respite_mana: float = 0.25              # ... of spell points the healers give back between two waves
    gold_per_level: int = 40                # reward of a defence, times the level of the last wave, for the whole party
    defended: int = 20                      # standing for a beaten assault ...
    retaken: int = 30                       # ... for a stronghold taken back ...
    broken: int = -30                       # ... for a pledge that was not kept ...
    cleared: int = 1                        # ... and per pack beaten above ground, as long as it is below 0
    closed: int = -50                       # at this standing and below the gates stay closed
    honoured: int = 40                      # from this standing on the beds are free
    falls_after: int = 2                    # assaults in a row the garrison had to meet alone
    relief_days: int = 30                   # until the realm takes a fallen stronghold back


STRONGHOLD_RULES = StrongholdRules()


@dataclass
class Hold:
    """What the party has to do with one stronghold. Times are minutes of the game clock."""
    site: int
    pressure: float
    standing: int = 0
    state: str = CALM
    pledged_until: int = -1                 # a service was used; until then the party owes a defence
    bound: bool = False                     # the pledge held when the host was announced: this defence is a duty
    due: int = 0                            # when the host arrives
    ends: int = 0                           # when the garrison fights alone, or the realm retakes a fallen place
    waves_beaten: int = 0
    respite: int = 0                        # until then the next wave of an occupying host waits; later it has recovered
    assaults: int = 0                       # hosts so far; tells them apart
    alone: int = 0                          # assaults in a row the garrison met alone
    warned_of: int = 0                      # number of the last host the party has heard of
    seen: int = 0                           # up to when its life has been worked out


def _span(minutes: int) -> str:
    hours = max(1, math.ceil(minutes / MINUTES_PER_HOUR))
    return count(hours, "hour") if hours < 48 else count(round(hours / 24), "day")


class Strongholds:
    """The strongholds of one game."""

    def __init__(self, world, clock: GameClock | None = None, quests=None, rules: StrongholdRules = STRONGHOLD_RULES):
        self.world, self.clock, self.quests, self.rules = world, clock or GameClock(), quests, rules
        self.sites = {s.id: s for s in strongholds(world)}
        self.holds: dict[int, Hold] = {}                  # those the party has come near
        self.tile: tuple[int, int] | None = None          # where the party is
        self._news: list[str] = []
        self.regard = lambda site: 0.0                    # what its people adds to the standing, see ``reputation``
        self.heard = lambda site, by: None                # called with every change of a standing

    # -------------------------------------------------------------- where ----
    def _gap(self, site, tile) -> float:
        cfg = self.world.config
        return math.hypot(wrap_delta(site.x - tile[0], cfg.width, cfg.wrap_x), site.y - tile[1])

    def near(self, tile) -> list:
        """The strongholds whose land a tile belongs to, nearest first."""
        found = sorted((self._gap(s, tile), s.id) for s in self.sites.values())
        return [self.sites[i] for d, i in found if d <= self.rules.reach]

    def arrive(self, tile: tuple[int, int]) -> None:
        """The party is in this world tile now."""
        if tile == self.tile:
            return
        self.tile = tile
        for s in self.near(tile):
            if s.id not in self.holds:
                rng = py_rng(self.world.config.seed, "stronghold", s.id)
                self.holds[s.id] = Hold(s.id, float(rng.randint(*self.rules.first)), seen=self.clock.minutes)
                where = "here" if (s.x, s.y) == tile else count(max(1, round(self._gap(s, tile))), "tile") + " away"
                self._tell(f"The sect outpost {s.name} stands {where}: beds, traders and healers, and walls that need defenders.")
            else:
                self._herald(self.holds[s.id])

    # -------------------------------------------------------------- facts ----
    def danger(self, site: int) -> int:
        s = self.sites[site]
        return int(self.world.fields["danger"][s.y, s.x])

    def standing(self, site: int) -> int:
        return round(max(-100.0, min(100.0, self.deeds(site) + self.regard(site))))

    def deeds(self, site: int) -> int:
        """The part of the standing that the party has earned here."""
        return self.holds[site].standing if site in self.holds else 0

    def waves(self, site: int) -> int:
        tier = self.danger(site)
        return next(n for top, n in self.rules.waves if tier >= top)

    def wave_level(self, site: int, wave: int) -> int:
        """Monster level of a wave, counted from 0: it rises by one each time, up to that of the land. The warlord stands above it."""
        return max(1, round(level_of(self.danger(site))) - self.waves(site) + 1 + wave)

    def reward(self, site: int) -> int:
        return self.rules.gold_per_level * self.wave_level(site, self.waves(site) - 1)

    def honoured(self, site: int) -> bool:
        return self.standing(site) >= self.rules.honoured

    def refusal(self, site: int) -> str | None:
        """Why the services of a stronghold are closed to the party, or None. Any other place never refuses."""
        h = self.holds.get(site)
        if h is None:
            return None
        name = self.sites[site].name
        if h.state == FALLEN:
            return f"{name} has fallen. Nobody serves here until the monsters are driven out."
        if h.state == SIEGE:
            return f"{name} is under attack. Everybody is on the walls."
        if self.standing(site) <= self.rules.closed:
            return f"{name} does not open to " + ("those who let it down" if h.standing < 0 else "the party: its people think too badly of it") + ". Clear the land around it, or stand on its walls when the next host comes."
        return None

    def admit(self, site: int) -> None:
        """Raises ``ShopError`` if the party gets no service here."""
        why = self.refusal(site)
        if why is not None:
            raise ShopError(why)

    def can_fight(self, site: int) -> bool:
        h = self.holds.get(site)
        return h is not None and h.state in (SIEGE, FALLEN)

    def report(self, site: int) -> dict:
        """All there is to say about a stronghold, for a user interface."""
        h, r, now = self.holds.get(site) or Hold(site, 0.0), self.rules, self.clock.minutes
        waves, name = self.waves(site), self.sites[site].name
        unrest = "quiet" if h.pressure < 35 else "restless" if h.pressure < 70 else "swarming with monsters"
        if h.state == WARNED:
            text = f"A host marches on {name}. It arrives in {_span(h.due - now)}."
        elif h.state == SIEGE:
            text = f"The host is at the walls: wave {h.waves_beaten + 1} of {waves}. The garrison holds out for {_span(h.ends - now)}."
        elif h.state == FALLEN:
            text = f"{name} is in the hands of monsters. {waves} waves have to be beaten to take it back."
        else:
            text = f"No host is in sight. The land around is {unrest}."
        if h.state == FALLEN:
            duty = ""
        elif h.state in (WARNED, SIEGE):
            duty = "The party has given its word to stand on the walls." if h.bound else \
                "The party owes nothing here, but every sword is welcome."
        elif h.pledged_until > now:
            duty = f"The party is pledged to its defence for {_span(h.pledged_until - now)}."
        else:
            duty = f"Whoever sleeps, trades or heals here is pledged to its defence for {r.pledge_days} days."
        return {"site": site, "name": name, "danger": self.danger(site), "state": h.state, "standing": self.standing(site),
                "word": word(self.standing(site)),
                "pressure": round(h.pressure), "text": text, "duty": duty, "bound": h.bound, "waves": waves,
                "beaten": h.waves_beaten, "level": self.wave_level(site, min(h.waves_beaten, waves - 1)),
                "top": self.wave_level(site, waves - 1),
                "recommended": self.wave_level(site, waves - 1) + 2, "reward": self.reward(site), "can_fight": self.can_fight(site),
                "refusal": self.refusal(site)}

    # ------------------------------------------------------- what happens ----
    def _tell(self, text: str) -> None:
        self._news.append(text)

    def news(self) -> list[str]:
        """What has happened since the last call, to be shown to the player."""
        out, self._news = self._news, []
        return out

    def used(self, site: int) -> None:
        """The party has used a service: it owes the place a defence."""
        h = self.holds.get(site)
        if h is None or self.rules.pledge_days <= 0:
            return
        now = self.clock.minutes
        if h.pledged_until <= now:
            self._tell(f"The party is pledged to the defence of {self.sites[site].name} for the next {self.rules.pledge_days} days.")
        h.pledged_until = max(h.pledged_until, now + self.rules.pledge_days * MINUTES_PER_DAY)
        if h.state == WARNED and not h.bound:             # it knew of the host and took the bed anyway
            self._bind(h)

    def change_standing(self, site: int, by: int) -> None:
        """Something other than a siege has changed what the garrison thinks of the party, see ``guards``."""
        if site in self.holds:
            self._change(self.holds[site], by)

    def beaten(self, tile: tuple[int, int], kind: str = "land") -> None:
        """The party has won a fight in the land of a stronghold: ``kind`` "land", "dungeon" or "boss"."""
        for s in self.near(tile):
            h = self.holds.get(s.id)
            if h is None or h.state != CALM:
                continue
            h.pressure = max(0.0, h.pressure - dict(self.rules.beaten)[kind])
            if kind == "land" and h.standing < 0:
                closed = self.standing(s.id) <= self.rules.closed
                h.standing = min(0, h.standing + self.rules.cleared)
                if closed and self.standing(s.id) > self.rules.closed:
                    self._tell(f"{s.name} has seen what the party does for the land. Its gates are open again.")

    def tick(self) -> None:
        """Work out what time has brought. Call it after the clock has moved."""
        for h in self.holds.values():
            self._live(h)

    def _live(self, h: Hold) -> None:
        now, r = self.clock.minutes, self.rules
        while True:
            if h.state == CALM:
                full = h.seen + max(0, math.ceil((100.0 - h.pressure) * MINUTES_PER_DAY / r.per_day))
                if full > now:
                    h.pressure += (now - h.seen) * r.per_day / MINUTES_PER_DAY
                    h.seen = now
                    return
                h.seen, h.pressure = full, 100.0
                self._announce(h)
            elif h.state == WARNED:
                if h.due > now:
                    return
                h.seen, h.state, h.waves_beaten = h.due, SIEGE, 0
                if self._knows(h) and h.ends > now:
                    self._tell(f"The host has reached {self.sites[h.site].name}. The garrison holds out for {_span(h.ends - now)}.")
            else:
                if h.ends > now:
                    return
                h.seen = h.ends
                self._relieved(h) if h.state == FALLEN else self._alone(h)

    def _knows(self, h: Hold) -> bool:
        """Whether news of a stronghold reaches the party: riders look for those who gave their word."""
        return h.bound or self.tile is not None and self._gap(self.sites[h.site], self.tile) <= self.rules.reach

    def _announce(self, h: Hold) -> None:
        r = self.rules
        h.state, h.assaults, h.waves_beaten = WARNED, h.assaults + 1, 0
        h.due = h.seen + r.warning_hours * MINUTES_PER_HOUR
        h.ends = h.due + r.siege_hours * MINUTES_PER_HOUR
        h.bound = False
        if h.pledged_until > h.seen:
            self._bind(h)
        else:
            self._herald(h)

    def _herald(self, h: Hold) -> None:
        """Tell the party of a host once, if the news reaches it."""
        if h.state in (WARNED, SIEGE) and h.warned_of < h.assaults and h.ends > self.clock.minutes and self._knows(h):
            h.warned_of = h.assaults
            self._tell(self.report(h.site)["text"] + (" The party has given its word to be there." if h.bound else
                                                      " The garrison calls for help."))

    def _bind(self, h: Hold) -> None:
        """This defence is a duty now."""
        h.bound, h.warned_of = True, 0
        self._herald(h)
        if self.quests is not None and h.ends > self.clock.minutes:
            s, waves = self.sites[h.site], self.waves(h.site)
            self.quests.give("defend", s, id=self._quest(h), title=f"Defend {s.name}",
                             text=f"A host marches on {s.name}. Stand on its walls when it comes and beat {waves} waves, up to "
                                  f"monster level {self.wave_level(h.site, waves - 1)}. The party has slept and traded there and is bound by its word.",
                             level=self.wave_level(h.site, waves - 1), gold=self.reward(h.site), xp=0, deadline=h.ends,
                             can_drop=False, data={"assault": h.assaults, "due": h.due})

    @staticmethod
    def _quest(h: Hold) -> str:
        return f"defend:{h.site}:{h.assaults}"

    def _change(self, h: Hold, by: int) -> None:
        before, h.standing = h.standing, max(-100, min(100, h.standing + by))
        self.heard(h.site, h.standing - before)

    def _alone(self, h: Hold) -> None:
        """The garrison has met an assault without the party."""
        r, name, knows = self.rules, self.sites[h.site].name, self._knows(h)
        h.alone += 1
        fallen = h.alone >= r.falls_after
        if knows:
            self._tell(f"{name} has fallen. The host is within its walls." if fallen else
                       f"The garrison of {name} has thrown the host back alone, and paid for it dearly.")
        if h.bound:
            shut = self.standing(h.site) > r.closed
            self._change(h, r.broken)
            self._tell(f"The party did not keep its word to {name}. Its standing there falls to {self.standing(h.site)}."
                       + (" The gates are closed to it." if shut and self.standing(h.site) <= r.closed else ""))
            if self.quests is not None and self.quests.get(self._quest(h)) is not None:
                self.quests.fail(self._quest(h))
        self._settle(h, 30.0)
        if fallen:
            h.state, h.ends = FALLEN, h.seen + r.relief_days * MINUTES_PER_DAY

    def _relieved(self, h: Hold) -> None:
        if self._knows(h):
            self._tell(f"The realm has taken {self.sites[h.site].name} back.")
        h.alone = 1                                       # the new garrison is weak
        self._settle(h, 30.0)

    def _settle(self, h: Hold, pressure: float) -> None:
        h.state, h.pressure, h.bound, h.waves_beaten = CALM, pressure, False, 0

    # ---------------------------------------------------------- the fight ----
    def wave(self, site: int, party, dark: bool | None = None):
        """The next wave as an ``Encounter``. After a flight the same wave comes again."""
        from ..dungeon import HORDE, STANDARD, THEMES, WARLORD, make_boss, make_pack, spawn_pack      # they import this package
        from ..rpg import Encounter

        h = self.holds[site]
        if not self.can_fight(site):
            raise ValueError("there is nothing to fight here")
        if h.state == FALLEN and h.waves_beaten and self.clock.minutes > h.respite:
            h.waves_beaten = 0
            self._tell("The monsters have used the time. Their ranks are full again.")
        key = mix(self.world.config.seed, "assault", site, h.assaults)
        theme = py_rng(key).choice(sorted(THEMES))        # one kind of monster to a host
        rng, level = py_rng(key, "wave", h.waves_beaten), self.wave_level(site, h.waves_beaten)
        if h.waves_beaten == self.waves(site) - 1:
            pack = make_boss(rng, 0, -1, level, theme, WARLORD)
        else:
            pack = make_pack(rng, 0, -1, HORDE if h.waves_beaten % 2 == 0 else STANDARD, level, theme)
        alive = sum(1 for m in party.members if m.alive)
        fight = Encounter(party, spawn_pack(pack, rng, alive, members=len(party.members), aspect_key=(key, "host")),
                          seed=mix(key, h.waves_beaten, self.clock.minutes) & 0x7FFFFFFF,
                          dark=self.clock.darkness if dark is None else dark)
        count = sum(len(g) for g in fight.monsters.groups)
        last = h.waves_beaten == self.waves(site) - 1
        self._tell(f"Wave {h.waves_beaten + 1} of {self.waves(site)}: " + (f"{pack.name} leads the last of the host." if last else
                                                                          f"{count} attackers."))
        return fight

    def after_wave(self, site: int, party, won: bool) -> bool:
        """Call when the fight of a wave is decided and the party lives. True if the whole assault is beaten."""
        h, r, name = self.holds[site], self.rules, self.sites[site].name
        now = self.clock.minutes
        if not self.can_fight(site):                      # time ran out during the fight
            return False
        if h.state == SIEGE:
            h.ends = min(h.ends, now + r.respite_minutes)
        if not won:
            self._tell("The party falls back behind the walls. The wave comes again" + (
                f"; the garrison holds out for {_span(h.ends - now)}." if h.state == SIEGE else "."))
            return False
        h.waves_beaten += 1
        h.respite = now + r.respite_minutes
        if h.waves_beaten < self.waves(site):
            _respite(party, r)
            self._tell("The wave is broken. Healers run along the walls while the next one forms.")
            return False
        retaken, h.alone = h.state == FALLEN, 0
        self._change(h, r.retaken if retaken else r.defended)
        self._tell(f"{name} is free again." if retaken else f"The host is beaten, and {name} stands.")
        self._tell(f"The standing of the party there is {self.standing(site)} now.")
        quest = self.quests.get(self._quest(h)) if self.quests is not None else None
        if quest is not None:
            self._news += self.quests.finish(quest.id, party)
        else:
            gold = self.reward(site)
            living = heroes(m for m in party.members if m.alive)
            for i, m in enumerate(living):
                m.gold += gold // len(living) + (i < gold % len(living))
            self._tell(f"The garrison pays {gold} gold.")
        self._settle(h, 0.0)
        h.seen = now
        return True

    # --------------------------------------------------------------- save ----
    def to_dict(self) -> dict:
        return {"holds": [asdict(h) for h in self.holds.values()], "tile": self.tile}

    def load(self, data: dict) -> None:
        """The state of ``to_dict``. The clock and the quests must have been loaded before."""
        self.holds = {d["site"]: Hold(**d) for d in data.get("holds", []) if d["site"] in self.sites}
        self.tile = tuple(data["tile"]) if data.get("tile") else None


def _respite(party, rules: StrongholdRules) -> None:
    for m in party.members:
        if m.alive:
            m.hp = min(m.max_hp, max(m.hp, m.hp + math.ceil(m.max_hp * rules.respite)))
            m.stamina = min(m.max_stamina, m.stamina + math.ceil(m.max_stamina * rules.respite))
            for pool in m.sp.values():
                pool[0] = min(pool[1], pool[0] + math.ceil(pool[1] * rules.respite_mana))
