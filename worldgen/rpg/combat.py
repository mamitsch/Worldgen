"""Turn-based combat in the manner of Wizardry VI/VII.

Each round every combatant picks an action; then all actions are carried out
in order of initiative. The party stands in two rows (the first three in
front), the monsters in groups one behind the other. Ranges follow the
Wizardry VII manual: a short weapon reaches from the front row to the first
two groups, an extended one (spear, halberd) from any row to the first two,
a thrown one to the third group, and bows, slings, firearms, breath and
spells reach everything. Every swing is three rolls: to hit, to penetrate,
damage.

    enc = Encounter(party, [wolves, [shaman]], seed=1)
    enc.options(hero)                       # what this character can do now
    events = enc.round({hero: Attack(0), mage: Cast("sleep", 2, 0)})
    result = enc.run()                      # or let both sides fight it out

Characters without an order act on their own (``auto_action``), monsters
always do. Everything that happens comes back as ``Event`` objects.
"""
from __future__ import annotations

import random
from collections import Counter
from dataclasses import dataclass, field

from ..core import py_rng
from ..words import a as an
from ..data.behavior import NORMAL, STALKER, TERRITORIAL, TIMID
from . import rules as R
from .actor import Actor, AttackProfile, Condition
from .beasts import heroes, spirit_beast, tame_kind, taming_chance
from .items import ITEM_BY_KEY, Item
from .lineage import BLINDNESS
from .legends import FULL_FORCE, MERCY_SHARE, STAY_HIDDEN
from .loot import hand_out, handed_text, roll_loot, stack_name
from .magic import Event, apply_damage, cast, grievous_wound, inflict, item_effect, item_power, kill, \
    play_chance, read_chance, rebirth, wear_out
from .monsters import Monster, MonsterTemplate, varied
from .rally import COMMANDS, Command
from .rules import DEFAULT_RULES, Dice, Rules, clamp
from .spells import Spell, spell as get_spell
from .tiers import BEFORE_COMBAT, HIDE_AND_STRIKE, IN_COMBAT, IN_DARKNESS


# ------------------------------------------------------------------ actions
@dataclass
class Attack:
    """Attack with the weapons in hand. ``target``: an actor, or the number of an enemy
    group (0 is the nearest), or None for the nearest in reach."""
    target: "Actor | int | None" = None
    mode: str | None = None          # swing, thrust, bash ...: one of the weapon's modes
    berserk: bool = False            # Fighter: double damage, worse armour class


@dataclass
class Cast:
    spell: "Spell | str"
    power: int = 1
    target: "Actor | int | None" = None   # actor, enemy group number, or None


@dataclass
class UseItem:
    item: "Item | str"
    target: "Actor | int | None" = None


@dataclass
class Equip:
    """Change weapons in the middle of a fight (costs the round), e.g. when the arrows run out."""
    item: "Item | str"
    slot: str | None = None


@dataclass
class Defend:
    pass


@dataclass
class Hide:
    pass


@dataclass
class Breathe:
    target: int = 0                  # enemy group


@dataclass
class Dispel:
    target: int = 0                  # enemy group of undead


@dataclass
class Rally:
    """A leader spends its turn on its followers, see ``rally``."""
    command: str


@dataclass
class Tame:
    """Win over a wounded wild beast, see ``beasts``."""
    target: "Actor | int" = 0


@dataclass
class Flee:
    pass


@dataclass
class Cloud:
    spell: Spell
    power: int
    caster: Actor
    group: list
    turns: int


class Side:
    def __init__(self, name: str, groups: list[list[Actor]]):
        self.name = name
        self.groups = [list(g) for g in groups]
        self.clouds: list[Cloud] = []       # clouds lying ON this side's groups

    @property
    def actors(self) -> list[Actor]:
        return [a for g in self.groups for a in g]

    def live_groups(self) -> list[list[Actor]]:
        return [g for g in self.groups if any(a.in_fight for a in g)]

    def row_of(self, actor: Actor) -> int:
        for i, g in enumerate(self.live_groups()):
            if actor in g:
                return i
        return 99

    @property
    def standing(self) -> list[Actor]:
        return [a for a in self.actors if a.in_fight]

    @property
    def defeated(self) -> bool:
        """No one left who could still fight on (sleepers and the paralysed still count)."""
        return not self.standing


# who finds the hidden, and who brings light into the dark
KEEN_SENSES = frozenset({"animal", "undead", "dragon"})
LIGHT_BEARERS = frozenset({"humanoid", "outlaw"})
UNSEEN = (30, 15)                                       # percent to surprise foes without a light, those with keen senses less
# gifts of the blood by stage, see ``lineage``
FANGS = (0, 30, 40, 50)                                 # percent of hits that poison
FURY = (0, 10, 20, 30)                                  # percent of attacks followed by another
CLAWS = (0, 1, 2, 3)                                    # percent killing blow, whatever the level of the foe
MIRAGE = (0, 10, 15, 20)                                # percent of blows that strike an image
PACK_HIT, PACK_DAMAGE = (0, 5, 8, 12), (0, 10, 25, 40)  # where a companion has struck this round
STONE_ROUNDS = (0, 2, 3, 4)
SUNLIGHT = (0, 30, 45, 60)                              # percent a round to blind
SHAPE_DAMAGE, SHAPE_HIDE = 25, 15                       # percent, of the dragon shape
BREATH_SLOWS = 35                                       # percent, from the second stage
BREATHS = {"water": "frost", "earth": "dust and stone", "air": "lightning"}
# what keeps a creature from acting at all, and what a boss of great ``resolve`` throws off
SHACKLES = (R.ASLEEP, R.PARALYZED, R.AFRAID, R.CHARMED)
RALLY_CHANCE = 0.7          # that a leader who could help its followers does so
SWARM_LIMIT = 9             # creatures in a group that keeps being called


@dataclass
class Result:
    winner: str | None              # "party", "monsters", "fled" or None while undecided
    rounds: int
    xp: int = 0
    xp_each: int = 0
    gold: int = 0                   # coins found on the fallen, already shared out among the living
    events: list = field(default_factory=list)
    level_ups: dict = field(default_factory=dict)
    loot: list = field(default_factory=list)   # (Item, count, receiver) found on the fallen, already handed out; receiver None: no room
    shares: dict = field(default_factory=dict)  # member uid -> experience; ``xp_each`` is their mean, see ``rules.xp_share``
    tamed: list = field(default_factory=list)   # spirit beasts won over, already with the party

    @property
    def log(self) -> str:
        return "\n".join(e.text for e in self.events if e.text)


class Encounter:
    def __init__(self, party, monsters: "list[list[Monster]] | list[Monster]", seed=0, rng: random.Random | None = None,
                 rules: Rules | None = None, award_xp: bool = True, loot: bool = True, dark: "bool | int" = False,
                 surprised: bool = False, faint: bool = False):
        """``dark``: 1 (or True) by moonlight, 2 in total darkness. Foes that carry light spoil it. A party without a light of
        its own (``Party.lit``) strikes badly there unless it sees in the dark, and may then surprise foes. ``surprised``: the party
        had no moment to hide before the fight. ``faint``: its light is on, but glimmers no brighter than the moon."""
        members = list(party.members if hasattr(party, "members") else party)
        self.rules = rules or getattr(party, "rules", DEFAULT_RULES)
        self.rng = rng or py_rng("encounter", seed, len(members))
        front, back = members[: self.rules.front_row], members[self.rules.front_row:]
        if monsters and not isinstance(monsters[0], (list, tuple)):
            monsters = [monsters]
        self.party = Side("party", [g for g in (front, back) if g])
        self.monsters = Side("monsters", [g for g in monsters if g])
        self.members = members
        self.home = party if hasattr(party, "beast_room") else None        # where a tamed beast goes
        self.tamed: list[tuple[Actor, Monster]] = []        # (who tamed it, the wild beast)
        for m in members:
            m.long_dead = not m.alive           # a lost fight brings back only those who fell in it
            m.conditions.pop("reborn", None)
        self._struck: dict[int, set[int]] = {}  # foe -> who has hit it this round
        self._stoned: set[int] = set()          # who has turned to living stone in this fight
        self.party_level = round(sum(m.level for m in members) / len(members)) if members else 1
        self.round_no = 0
        self.events: list[Event] = []
        self.winner: str | None = None
        self.award_xp = award_xp
        self.loot = loot                    # False: gold only, as before items could be found
        self.result: Result | None = None
        self._ev: list[Event] = []
        self._riposted: set[int] = set()    # who has struck back this round
        self.foes_stay = False              # they do not leave their place, so nobody follows a party that runs
        self.flee_tries = 0                 # failed attempts to run away so far
        self._fled_round = 0
        self._runners = 0                   # how many run this round
        self._commands_given: Counter = Counter()       # (leader uid, command) -> times
        self._rallied: dict[Actor, set] = {}            # leader -> {(follower, condition)} it gave
        self._volleyed: set[int] = set()    # whose second shot has flown this round
        self.ambushed = False               # the foes cannot act in the first round
        self.dark = bool(dark) and not any(LIGHT_BEARERS & t.kinds for t in self.monsters.actors)
        self.unlit = not getattr(party, "lit", True)
        self.gloom = 0 if not self.dark else int(dark) if self.unlit else int(faint)      # what the party's own eyes must cope with
        if not surprised:
            for m in members:
                if m.can_act and getattr(m, "stealth", -1) >= (IN_DARKNESS if self.dark else BEFORE_COMBAT):
                    self._hide(m, opening=True)
            self._ambush()
        self.opening = self._ev             # what happened before the first round
        self.events += self._ev

    def _ambush(self) -> None:
        """A legend of Shadow Arts brings the party close unseen: the foes miss the first round."""
        guide = next((m for m in self.members if m.can_act and m.legend("ninjutsu")), None)
        self.ambushed = guide is not None
        if guide is None and self.unlit and self.gloom and all(not BLINDNESS[m.sight][self.gloom] for m in self.members if m.alive):
            keen = any(t.deathless or KEEN_SENSES & t.kinds for t in self.monsters.actors)
            if self.rng.randint(1, 100) <= UNSEEN[keen]:
                self.ambushed = True
                self._say("ambush", text="Without a light the party comes unseen. The foes are taken unawares.")
        if guide:
            self._say("ambush", guide, text=f"{guide.name} leads the party into an ambush. The foes are taken unawares.")

    # ------------------------------------------------------------- geometry
    def side_of(self, actor: Actor) -> Side:
        return self.party if any(actor in g for g in self.party.groups) else self.monsters

    def foes_of(self, actor: Actor) -> Side:
        mine = self.side_of(actor)
        if actor.has(R.CHARMED):
            return mine
        return self.monsters if mine is self.party else self.party

    def allies_of(self, actor: Actor) -> Side:
        mine = self.side_of(actor)
        if actor.has(R.CHARMED):
            return self.monsters if mine is self.party else self.party
        return mine

    def distance(self, a: Actor, b: Actor) -> int:
        """The weapon range needed for ``a`` to strike ``b``, after the range chart of the
        Wizardry VII manual: short weapons reach from the party's front row to the first two
        monster groups, extended ones from any row to the first two groups, thrown ones to the
        third group, long ones everywhere. Monsters reach the party by the same chart."""
        sa, sb = self.side_of(a), self.side_of(b)
        if sa is sb:
            return R.SHORT if any(a in g and b in g for g in sa.groups) else R.EXTENDED
        party_row = self.party.row_of(a if sa is self.party else b)
        monster_row = self.monsters.row_of(b if sa is self.party else a)
        if monster_row >= 3:
            return R.LONG
        if monster_row == 2:
            return R.THROWN
        return R.SHORT if party_row == 0 else R.EXTENDED

    def reachable(self, actor: Actor, reach: int) -> list[Actor]:
        out = [t for t in self.foes_of(actor).standing if t is not actor and self.distance(actor, t) <= reach]
        seen = [t for t in out if not t.has(R.HIDDEN)]
        return seen or out

    def _group(self, actor: Actor, index: int) -> list[Actor]:
        groups = self.foes_of(actor).live_groups()
        if not groups:
            return []
        return groups[clamp(index, 0, len(groups) - 1)]

    # -------------------------------------------------------------- options
    def options(self, actor: Actor) -> dict:
        """What ``actor`` can do this round, for a user interface."""
        if not actor.can_act:
            return {"can_act": False}
        profiles = actor.attack_profiles(self.rules)
        reach = max(p.reach for p in profiles) if profiles else R.SHORT
        groups = self.foes_of(actor).live_groups()
        return {
            "can_act": True,
            "attack_groups": [i for i, g in enumerate(groups)
                              if any(self.distance(actor, t) <= reach for t in g if t.in_fight)],
            "attack_modes": list(actor.weapon_modes()) if actor.is_character else [p.mode for p in profiles],
            "spells": [] if actor.has(R.SILENCED) and actor.legend("oratory") < 2 else
                      [{"key": s.key, "name": s.name, "max_power": actor.max_power(s), "target": s.target,
                        "cost": s.cost} for s in actor.castable() if s.combat and actor.max_power(s) > 0],
            "items": [it.key for it in getattr(actor, "inventory", []) if it.usable_in_battle],
            "use": [{"key": it.key, "name": it.name, "kind": it.kind, "target": it.use_target,
                     "count": actor.count(it.key)}
                    for it in dict.fromkeys(getattr(actor, "inventory", [])) if it.usable_in_battle],
            "ammo": actor.ammo_status() if actor.is_character else None,
            "equip": [it.key for it in self._spare_weapons(actor)] if actor.is_character else [],
            "hide": getattr(actor, "stealth", -1) >= (HIDE_AND_STRIKE if actor.has(R.HIDDEN) else IN_COMBAT),
            "breathe": self._can_breathe(actor),
            "dispel": "dispel" in actor.abilities,
            "berserk": "berserk" in actor.abilities,
            "tame": [i for i, g in enumerate(groups) if self.tameable(actor, g)],
            "flee": self.side_of(actor) is self.party,
            "flee_chance": self.flee_chance(),
            "pursuers": sorted({t.template.name for t in self.pursuers()}),
            "enemy_groups": [[{"name": t.name, "hp": t.hp, "hp_max": t.max_hp, "conditions": sorted(t.conditions)}
                              for t in g if t.in_fight] for g in groups],
        }

    def state(self) -> dict:
        """Both sides as plain data, for drawing the battle after each round."""
        def one(a):
            return {"uid": a.uid, "name": a.name, "level": a.level, "hp": a.hp, "hp_max": a.max_hp,
                    "stamina": a.stamina, "stamina_max": a.max_stamina, "armor_class": a.armor_class(),
                    "conditions": sorted(a.conditions), "alive": a.alive, "fled": a.fled,
                    "kinds": sorted(a.kinds), "summoned": a.summoned}
        return {"round": self.round_no, "winner": self.winner,
                "party": [[one(a) for a in g] for g in self.party.groups],
                "monsters": [[one(a) for a in g if not a.fled] for g in self.monsters.live_groups()]}

    # --------------------------------------------------------------- a round
    def round(self, orders: dict | None = None) -> list[Event]:
        """Play one round. ``orders`` maps party members to actions."""
        if self.winner:
            return []
        self.round_no += 1
        self._ev = []
        self._riposted.clear()
        self._volleyed.clear()
        self._struck.clear()
        orders = dict(orders or {})
        plan = []
        for actor in self.party.actors + self.monsters.actors:
            if not actor.in_fight or (self.ambushed and self.round_no == 1 and actor not in self.members):
                continue
            action = orders.get(actor)
            if action is None:
                action = self.auto_action(actor)
            first = 100 * (self.round_no == 1 and actor.higher_dao == "silent_lightning")
            plan.append((actor.initiative(self.rng, self.rules) + first, self.rng.random(), actor, action))
            if isinstance(action, Defend):
                actor.add_condition(R.DEFENDING, 1)
            for _ in range(actor.template.actions - 1 if isinstance(actor, Monster) else 0):
                more = self.auto_action(actor)
                if isinstance(more, Rally) and isinstance(action, Rally):
                    more = Attack()                                  # one command a round
                if not isinstance(more, Defend):
                    plan.append((actor.initiative(self.rng, self.rules), self.rng.random(), actor, more))
        self._runners = sum(isinstance(p[3], Flee) and p[2] in self.members for p in plan)
        plan.sort(key=lambda t: (-t[0], t[1]))
        for _, _, actor, action in plan:
            if self.winner or self._decided():
                break
            self._act(actor, action)
        if not self.winner:
            self._end_of_round()
            self._decided()
        for e in self._ev:
            e.round = self.round_no
        self.events += self._ev
        return self._ev

    def run(self, max_rounds: int = 60, policy=None) -> Result:
        """Fight to the end. ``policy(encounter, character)`` may return an action per character."""
        while not self.winner and self.round_no < max_rounds:
            orders = {}
            if policy:
                for m in self.members:
                    if m.can_act:
                        a = policy(self, m)
                        if a is not None:
                            orders[m] = a
            self.round(orders)
        return self.result or Result(None, self.round_no, events=self.events)

    def _say(self, kind, actor=None, target=None, amount=0, text="", detail=""):
        self._ev.append(Event(kind, actor, target, amount, text, detail))

    def _decided(self) -> bool:
        if self.winner:
            return True
        if self.monsters.defeated:
            self.winner = "party"
        elif self.party.defeated:
            self.winner = "monsters"
        else:
            return False
        self._finish()
        return True

    def _finish(self):
        for side in (self.party, self.monsters):
            side.clouds.clear()
        for m in self.members:
            for c in (R.HIDDEN, R.DEFENDING, R.BLINKING, "berserk", "cheated_death", "reborn", "beast_shape", "stone_shape", R.CHARMED):
                m.conditions.pop(c, None)
        xp = each = gold = 0
        shares = {}
        ups = {}
        found = []
        won = [t for _, t in self.tamed]
        if self.winner == "party":
            for m in self.monsters.actors:
                if isinstance(m, Monster) and m.alive and m.has(R.STONED):
                    m.die()                               # what has turned to stone is beaten like the others
            fallen = [m for m in self.monsters.actors if isinstance(m, Monster) and (not m.alive or m in won) and not m.summoned]
            xp = sum(m.xp for m in fallen)
            alive = [m for m in self.members if m.alive]
            shares = {m.uid: int(sum(f.xp * R.xp_share(m.level, f.level, self.rules) for f in fallen) / len(alive) + 1e-6)
                      for m in alive}
            each = round(sum(shares.values()) / max(1, len(shares)))
            self._say("victory", text="The foes are gone." if not fallen else f"The party is victorious and gains {'about ' if len(set(shares.values())) > 1 else ''}{each} experience each.", amount=each)
            drop = roll_loot([m for m in fallen if m not in won], self.rng, items=self.loot)
            gold = drop.gold
            if gold and alive:
                purses = heroes(alive)
                for i, m in enumerate(purses):
                    m.gold += gold // len(purses) + (i < gold % len(purses))
                self._say("loot", text=f"The party finds {gold} gold.", amount=gold)
            for it, n in drop.items if alive else ():
                for who, part in hand_out(alive, it, n):
                    found.append((it, part, who))
                    self._say("loot", None, who, part, handed_text(it, [(who, part)], "picks up"), it.key)
            if self.award_xp:
                for m in alive:
                    got = m.gain_xp(shares[m.uid], self.rng)
                    if got:
                        ups[m.name] = got
                        for u in got:
                            self._say("level_up", m, text=f"{m.name} reaches {u.text()}.", amount=u.level)
        elif self.winner == "monsters":
            self._say("defeat", text="The party has fallen.")
        self.result = Result(self.winner, self.round_no, xp, each, gold, self.events, ups, found, shares, self._lead_home())

    # ------------------------------------------------------------ one action
    def _act(self, actor: Actor, action) -> None:
        rng = self.rng
        if not actor.in_fight:
            return
        if actor.has(R.ASLEEP):
            if rng.randint(1, 100) <= self.rules.wake_chance:
                actor.cure(R.ASLEEP)
                self._say("wake", actor, text=f"{actor.name} wakes up.")
            return
        if not actor.can_act:
            return
        if actor.has(R.NAUSEATED) and rng.random() < 0.4:
            return self._say("lost", actor, text=f"{actor.name} retches.", detail=R.NAUSEATED)
        if actor.has(R.AFRAID) and rng.random() < 0.5:
            if not actor.is_character and not actor.deathless and rng.random() < 0.4:      # a boss never leaves its hall
                actor.fled = True
                return self._say("flee", actor, text=f"{actor.name} runs away.")
            return self._say("lost", actor, text=f"{actor.name} cowers in fear.", detail=R.AFRAID)
        if actor.has(R.INSANE):
            roll = rng.random()
            if roll < 0.34:
                return self._say("lost", actor, text=f"{actor.name} babbles.", detail=R.INSANE)
            if roll < 0.67:
                mates = [a for a in self.side_of(actor).standing if a is not actor and self.distance(actor, a) == 0]
                if mates:
                    return self._attack(actor, Attack(rng.choice(mates)), friendly_fire=True)
        if isinstance(action, Attack):
            self._attack(actor, action)
        elif isinstance(action, Cast):
            self._cast(actor, action)
        elif isinstance(action, UseItem):
            self._use(actor, action)
        elif isinstance(action, Equip):
            self._equip(actor, action)
        elif isinstance(action, Defend):
            self._say("defend", actor, text=f"{actor.name} parries.")
        elif isinstance(action, Hide):
            self._hide(actor)
        elif isinstance(action, Breathe):
            self._breathe(actor, action)
        elif isinstance(action, Dispel):
            self._dispel(actor, action)
        elif isinstance(action, Rally):
            self._rally(actor, COMMANDS[action.command])
        elif isinstance(action, Tame):
            self._tame(actor, action)
        elif isinstance(action, Flee):
            self._flee(actor)
        else:
            raise TypeError(f"not an action: {action!r}")

    # -------------------------------------------------------------- leaders
    def _followers(self, leader: Actor) -> list[Actor]:
        return [a for a in self.side_of(leader).standing if a is not leader and not a.has(R.CHARMED)]

    def _brood_group(self, leader: Actor) -> list[Actor] | None:
        """The largest group behind the leader's call: where newcomers join."""
        packs = [g for g in self.side_of(leader).groups if leader not in g and not any(a.deathless for a in g)]
        return max(packs, key=len, default=None)

    def _command_for(self, leader: Actor) -> str | None:
        """The command that would help the followers now, if any."""
        if leader.has(R.SILENCED) or leader.has(R.CHARMED):
            return None
        mates, useful = self._followers(leader), []
        for key in leader.template.rally:
            c = COMMANDS[key]
            if self._commands_given[leader.uid, key] >= c.limit:
                continue
            if c.calls:
                group = self._brood_group(leader)
                good = group is not None and sum(a.in_fight for a in group) <= SWARM_LIMIT - 2 * c.calls
            elif c.heal:
                good = bool(mates) and sum(a.hp for a in mates) < 0.7 * sum(a.max_hp for a in mates)
            else:
                good = bool(mates) and 2 * sum(a.has(c.condition) for a in mates) < len(mates)
            good = good or 3 * sum(a.has(R.ASLEEP) or a.has(R.AFRAID) for a in mates) > len(mates)
            if good:
                useful.append(key)
        return self.rng.choice(useful) if useful else None

    def _rally(self, leader: Actor, c: Command) -> None:
        if leader.has(R.SILENCED):
            return self._say("lost", leader, text=f"{leader.name} commands without a voice.", detail=R.SILENCED)
        if leader.has(R.CHARMED):
            return
        mates = self._followers(leader)
        if not mates and not c.calls:
            return self._say("lost", leader, text=f"{leader.name} calls, but no one is left to answer.")
        self._commands_given[leader.uid, c.key] += 1
        self._say("rally", leader, None, len(mates), c.text.format(leader=leader.name), c.key)
        if c.calls:
            group = self._brood_group(leader)
            for _ in range(min(c.calls, SWARM_LIMIT - sum(a.in_fight for a in group)) if group else 0):
                m = group[0].template.spawn(self.rng, f"{group[0].template.name} {len(group) + 1}")
                m.summoned = True                       # worth neither experience nor loot
                group.append(m)
        for a in mates:
            for cond in (R.ASLEEP, R.AFRAID):               # nobody sleeps through this voice
                a.cure(cond)
            if c.heal:
                a.heal(max(1, round(a.max_hp * c.heal)))
            elif c.condition and a.add_condition(c.condition, c.turns, c.strength):
                self._rallied.setdefault(leader, set()).add((a, c.condition))

    def _lose_heart(self) -> None:
        """The gifts of a leader die with it."""
        for leader in [x for x in self._rallied if not x.in_fight]:
            touched = [(a, cond) for a, cond in self._rallied.pop(leader) if a.in_fight and a.has(cond)]
            for a, cond in touched:
                a.cure(cond)
            if touched:
                self._say("lose_heart", leader, text=f"With {leader.name} gone, its followers lose heart.")

    # ---------------------------------------------------------------- attack
    def _pick_target(self, actor: Actor, wanted, reach: int) -> Actor | None:
        options = self.reachable(actor, reach)
        if isinstance(wanted, Actor):
            if wanted.in_fight and (self.distance(actor, wanted) <= reach):
                return wanted
            mates = [t for g in self.side_of(wanted).groups if wanted in g for t in g if t in options]
            return self.rng.choice(mates) if mates else None
        if isinstance(wanted, int):
            group = [t for t in self._group(actor, wanted) if t in options]
            return self.rng.choice(group) if group else None
        if not options:
            return None
        nearest = min(self.distance(actor, t) for t in options)
        return self.rng.choice([t for t in options if self.distance(actor, t) == nearest])

    def to_hit_chance(self, actor: Actor, target: Actor, prof: AttackProfile, mode: str | None = None) -> int:
        rules = self.rules
        mode_hit = R.MODE_STEP * R.ATTACK_MODES.get(mode or prof.mode, (0, 0, 0))[0]
        v = actor.to_hit_base(rules) + prof.to_hit + mode_hit
        v += 5 * actor.strength(R.BLESSED) + 5 * actor.strength(R.ENCHANTED) + 5 * actor.strength(R.EMPOWERED)
        v -= 30 * actor.has(R.BLINDED) + 15 * actor.has(R.IRRITATED) + 10 * actor.has(R.AFRAID) \
            + 10 * actor.strength(R.WEAKENED)
        v += 20 * actor.has(R.HIDDEN)
        if self.gloom and actor.is_character:
            v -= BLINDNESS[actor.sight][self.gloom]
        v -= rules.to_hit_per_ac * self._armour(actor, target)
        if prof.reach >= R.THROWN:
            v -= target.strength("missile_shield")
        if "flying" in target.kinds or "flying" in target.abilities:
            v -= 0 if prof.reach >= R.THROWN else 5
        if (pack := actor.gift("pack")) and self._companion_struck(actor, target):
            v += PACK_HIT[pack]
        return int(clamp(v, rules.to_hit_min, rules.to_hit_max))

    @staticmethod
    def _armour(actor: Actor, target: Actor) -> float:
        """How well armoured the target is against this attacker, in points of armour class below 10."""
        v = 10 - target.armor_class()
        if v > DEFAULT_RULES.armour_full:
            v = (v + DEFAULT_RULES.armour_full) / 2
        return v * 2 / 3 if v > 0 and actor.higher_dao == "sharpness" else v

    def penetrate_chance(self, actor: Actor, target: Actor, prof: AttackProfile, mode: str | None = None) -> int:
        """The second roll of a swing (manual: to hit, to penetrate, damage): does the blow get
        through armour or hide? The manual gives the modifiers of the attack modes, not the roll."""
        rules = self.rules
        if actor.legend(prof.skill or "") > 1 or (prof.skill == "firearms" and actor.higher_dao == "living_metal"):
            return 100
        step = R.ATTACK_MODES.get(mode or prof.mode, (0, 0, 0))[1] + actor.strength(R.ENCHANTED)
        v = 100 - rules.penetrate_per_ac * self._armour(actor, target) + R.MODE_STEP * step + actor.dao_mod("pierce")
        return int(clamp(v, rules.penetrate_min, 100))

    def _attack(self, actor: Actor, action: Attack, friendly_fire: bool = False, free: bool = False) -> None:
        """``free``: the blow at a party that failed to run away. It is aimed at one of them, never a breath at all."""
        rng, rules = self.rng, self.rules
        profiles = actor.attack_profiles(rules)
        if not profiles:
            return
        if not actor.is_character:
            # a monster uses one of its attack forms per round
            usable = [p for p in profiles if friendly_fire or self.reachable(actor, p.reach)]
            if free:
                usable = [p for p in usable if not p.area] or usable
            if not usable:
                return self._say("wait", actor, text=f"{actor.name} cannot reach anyone.")
            profiles = [rng.choice(usable)]
        berserk = action.berserk and "berserk" in actor.abilities
        if berserk:
            actor.add_condition("berserk", 1)
        backstab = actor.has(R.HIDDEN)
        struck = cleaved = False
        if actor.is_character and actor.shots_left() == 0 and actor.equipment["weapon"] is not None:
            self._say("no_ammo", actor, text=f"{actor.name} has nothing left to shoot with the "
                                             f"{actor.equipment['weapon'].name}.")
        for prof in profiles:
            if prof.area:
                self._area_attack(actor, prof, action.target)
                struck = True
                continue
            mode = action.mode if (action.mode and actor.is_character and not prof.offhand
                                   and action.mode in actor.weapon_modes()) else prof.mode
            mode_dmg = R.ATTACK_MODES.get(mode, (0, 0, 0))[2]
            if mode in R.MODE_STRENGTH and actor.is_character:
                mode_dmg += max(0, actor.damage_bonus())        # bash and kick: strength counts twice
            attacks = prof.attacks
            if "lightning" in actor.abilities and not prof.offhand and rng.random() < 0.10 + actor.level * 0.01:
                attacks += 1
                self._say("lightning", actor, text=f"{actor.name} strikes like lightning!")
            if (fury := actor.gift("fury")) and rng.randint(1, 100) <= FURY[fury]:
                attacks += 1
                self._say("fury", actor, text=f"{actor.name} strikes again in fury.")
            target = None
            spent = False
            for _ in range(attacks):
                if not actor.can_act or spent:
                    break
                if target is None or not target.in_fight:
                    target = action.target if friendly_fire else self._pick_target(actor, action.target, prof.reach)
                if target is None:
                    if not struck:
                        self._say("wait", actor, text=f"{actor.name} cannot reach anyone.")
                    break
                struck = True
                for _ in range(prof.swings):
                    if not target.in_fight or not actor.can_act:
                        break
                    if actor.spend_stamina(prof.stamina * rules.swing_stamina):
                        self._say("exhausted", actor, text=f"{actor.name} collapses from exhaustion.")
                        break
                    if prof.uses:
                        if not actor.spend_shot(prof.uses):
                            spent = True
                            break
                        if not actor.count(prof.uses):
                            self._say("no_ammo", actor, text=f"{actor.name} has used the last {ITEM_BY_KEY[prof.uses].name}.",
                                      detail=prof.uses)
                    chance = self.to_hit_chance(actor, target, prof, mode)
                    helpless = target.helpless
                    if (mirage := target.gift("mirage")) and not helpless and rng.randint(1, 100) <= MIRAGE[mirage]:
                        self._say("miss", actor, target, text=f"{actor.name} strikes an image of {target.name}.", detail="image")
                        continue
                    if not helpless and rng.randint(1, 100) > chance:
                        self._say("miss", actor, target, text=f"{actor.name} {_verb(mode)} at {target.name} and misses.", detail=mode)
                        self._parried(target, actor)
                        continue
                    if not helpless and rng.randint(1, 100) > self.penetrate_chance(actor, target, prof, mode):
                        self._say("glance", actor, target, text=f"{actor.name}'s blow glances off {target.name}.", detail=mode)
                        self._parried(target, actor)
                        continue
                    dmg = prof.dice.roll(rng) + mode_dmg
                    force = max(actor.skill("power_strike") // 2, FULL_FORCE[actor.legend("power_strike")])
                    if force and rng.randint(1, 100) <= force:
                        dmg = prof.dice.maximum + mode_dmg
                    dmg = max(1, dmg)
                    mult = 1
                    if helpless and not target.has(R.DEFENDING):
                        mult *= rules.helpless_damage
                    if mode in R.MODE_DOUBLE:
                        mult *= 2
                    if backstab:
                        mult *= rules.backstab_damage + (actor.branch("ninjutsu") == "assassin")
                    if berserk:
                        mult *= 2
                    if prof.reach >= R.THROWN and actor.legend("eagle_eye") > 1 and rng.random() < 0.25:
                        mult *= 2
                    dmg = max(1, self._blow(actor, target, dmg * mult))
                    self._say("hit", actor, target, dmg, f"{actor.name} {_verb(mode)} {target.name} for {dmg}.", mode)
                    if prof.skill and self.is_worthy(actor, target) and actor.use_skill(prof.skill, rng, rules):
                        self._say("skill", actor, amount=1, text=f"{actor.name} improves in {prof.skill.replace('_', ' ')}.", detail=prof.skill)
                    crit = prof.crit + actor.killing_blow(helpless, backstab) - target.level // 2
                    if crit > 0 and actor.branch("kirijutsu") == "headsman" and target.hp < target.max_hp // 2:
                        crit += 5
                    if (claws := actor.gift("claws")) and prof.reach < R.THROWN:
                        crit = max(0, crit) + CLAWS[claws]
                    sever = actor.legend("kirijutsu")
                    immune = getattr(target, "crit_immune", False) and not sever
                    roll = rng.randint(1, 100) if crit > 0 and not immune else 1000
                    critical = roll <= crit
                    if critical and (not target.deathless or sever > 1 and target.hp < target.max_hp * MERCY_SHARE) \
                            and not rebirth(target, actor, self._ev):
                        target.die()
                        self._say("critical", actor, target, text=f"{actor.name} kills {target.name} with a single blow!")
                        self._say("death", actor, target, text=f"{target.name} dies.")
                        break
                    apply_damage(target, dmg, actor, self._ev, rng)
                    if critical and target.alive:           # a boss: the blow goes deep, but not deep enough
                        grievous_wound(target, dmg * (rules.wound_damage - 1), actor, self._ev, rng, rules)
                    if target.alive and crit < roll <= crit + 10 and actor.branch("kirijutsu") == "nerve_strike" \
                            and not target.deathless:
                        inflict(target, R.PARALYZED, 1, 1, actor, self._ev)
                    if (fangs := actor.gift("fangs")) and target.alive and rng.randint(1, 100) <= FANGS[fangs]:
                        inflict(target, R.POISONED, 4, 1 + actor.level // 3, actor, self._ev)
                    left, chance = actor.dao_strike
                    if left and target.alive and rng.randint(1, 100) <= chance:
                        inflict(target, left, 3, 1 + actor.level // 5, actor, self._ev)
                    if target.alive and prof.condition and rng.randint(1, 100) <= prof.chance:
                        r = clamp(target.resist(prof.realm) if prof.realm else 0, 0, 90)
                        if rng.randint(1, 100) > r:
                            inflict(target, prof.condition, PERMANENT_OR(prof.condition, rng), 1 + actor.level // 5,
                                    actor, self._ev)
                if not target.alive and prof.skill == "sword" and actor.branch("sword") == "cleaver" and not cleaved:
                    cleaved = True
                    near = [t for t in self.reachable(actor, prof.reach) if t is not target]
                    if near:
                        self._extra_blow(actor, rng.choice(near), prof, "cleave", f"{actor.name}'s blow carries on.")
            if target is not None and prof.reach >= R.THROWN:
                self._second_shot(actor, target, prof)
        if backstab:
            stay = STAY_HIDDEN * (actor.higher_dao == "night") + STAY_HIDDEN // (2 if actor.higher_dao == "night" else 1) \
                * (actor.legend("ninjutsu") > 1)
            if stay and rng.randint(1, 100) <= stay:
                self._say("hide", actor, text=f"{actor.name} is gone again before the blow is understood.")
            else:
                actor.cure(R.HIDDEN)

    @staticmethod
    def _dao_damage(actor: Actor, target: Actor, dmg: int) -> int:
        return dmg * (100 + actor.dao_mod("damage")) // 100 - target.dao_mod("guard")

    def _companion_struck(self, actor: Actor, target: Actor) -> bool:
        return bool(self._struck.get(target.uid, set()) - {actor.uid})

    def _blow(self, actor: Actor, target: Actor, dmg: int) -> int:
        """Damage of a blow that got through, after the Dao and the blood of both. The target counts as struck from now on."""
        dmg = self._dao_damage(actor, target, dmg)
        more = SHAPE_DAMAGE * actor.has("beast_shape")
        if (pack := actor.gift("pack")) and self._companion_struck(actor, target):
            more += PACK_DAMAGE[pack]
        self._struck.setdefault(target.uid, set()).add(actor.uid)
        less = 100 - target.body_mod("physical")
        if target.has("beast_shape"):
            less = less * (100 - SHAPE_HIDE) // 100
        if (stone := target.gift("stone")) and target.uid not in self._stoned and target.hp - dmg < target.max_hp // 2 and target.alive:
            self._stoned.add(target.uid)
            target.add_condition("stone_shape", STONE_ROUNDS[stone])
            self._say("gift", target, text=f"The skin of {target.name} turns to stone.", detail="stone")
        if target.has("stone_shape"):
            less //= 2
        share = (100 + more) * less
        if share == 10000:
            return dmg
        exact = dmg * share / 10000
        return int(exact) + (self.rng.random() < exact - int(exact))        # small blows count, too

    def _second_shot(self, actor: Actor, target: Actor, prof: AttackProfile) -> None:
        """The Dao of the Storm: once a round another foe is shot at as well."""
        if actor.higher_dao != "storm" or actor.uid in self._volleyed or not actor.can_act:
            return
        others = [t for t in self.reachable(actor, prof.reach) if t is not target]
        if others and (not prof.uses or actor.spend_shot(prof.uses)):
            self._volleyed.add(actor.uid)
            self._extra_blow(actor, self.rng.choice(others), prof, "volley", f"{actor.name} looses a second shot.")

    def _extra_blow(self, actor: Actor, target: Actor, prof: AttackProfile, kind: str, text: str) -> None:
        """One plain swing outside the order of the round: a riposte, or a blow that carries on."""
        self._say(kind, actor, target, text=text)
        if self.rng.randint(1, 100) > self.to_hit_chance(actor, target, prof) \
                or self.rng.randint(1, 100) > self.penetrate_chance(actor, target, prof, prof.mode):
            return self._say("miss", actor, target, text=f"{actor.name} misses {target.name}.", detail=prof.mode)
        dmg = max(1, self._blow(actor, target, prof.dice.roll(self.rng)))
        self._say("hit", actor, target, dmg, f"{actor.name} {_verb(prof.mode)} {target.name} for {dmg}.", prof.mode)
        apply_damage(target, dmg, actor, self._ev, self.rng)

    def _riposte(self, actor: Actor, attacker: Actor) -> None:
        if actor.branch("sword") != "duelist" or actor.uid in self._riposted or not actor.can_act or not attacker.in_fight:
            return
        prof = next((p for p in actor.attack_profiles(self.rules) if p.skill == "sword"), None)
        if prof is not None and self.distance(actor, attacker) <= prof.reach:
            self._riposted.add(actor.uid)
            self._extra_blow(actor, attacker, prof, "riposte", f"{actor.name} strikes back.")

    def _parried(self, target: Actor, attacker: Actor) -> None:
        """A blow that did not get through is practice for the shield arm, and an opening for a duelist."""
        if self.side_of(target) is not self.side_of(attacker):
            self._riposte(target, attacker)
        if target.is_character and target.can_act and self.is_worthy(target, attacker):
            shield = target.equipment.get("offhand")
            if shield is not None and shield.kind == "shield":
                target.use_skill("shield", self.rng, self.rules)

    def is_worthy_fight(self, actor: Actor) -> bool:
        """Is anyone left on the other side the actor can still learn from?"""
        return any(self.is_worthy(actor, t) for t in self.foes_of(actor).standing)

    def is_worthy(self, actor: Actor, foe: Actor) -> bool:
        """Can ``actor`` learn from ``foe``? Measured by the average level of the party, so who levels fast
        goes on learning beside slower friends; a member below the average is measured by its own."""
        return actor.is_worthy(foe, self.rules, self.party_level if actor in self.members else None)

    def _area_attack(self, actor: Actor, prof: AttackProfile, wanted) -> None:
        index = wanted if isinstance(wanted, int) else None
        if isinstance(wanted, Actor):
            group = next((g for g in self.side_of(wanted).groups if wanted in g), [])
        else:
            groups = self.foes_of(actor).live_groups()
            group = groups[clamp(index if index is not None else self.rng.randrange(len(groups)), 0, len(groups) - 1)] if groups else []
        victims = [t for t in group if t.in_fight]
        if not victims:
            return
        self._say("breath", actor, text=f"{actor.name} breathes {BREATHS.get(prof.realm, prof.realm or 'fire')}!", detail=prof.realm or "")
        for t in victims:
            dmg = prof.dice.roll(self.rng)
            r = t.resist(prof.realm) if prof.realm else 0
            if r >= 100:
                continue
            if self.rng.randint(1, 100) <= clamp(r, 0, 90):
                dmg = (dmg + 1) // 2
            self._say("hit", actor, t, dmg, f"{t.name} takes {dmg}.", "breath")
            apply_damage(t, dmg, actor, self._ev, self.rng)
            if prof.condition and actor.is_character and t.alive and self.rng.randint(1, 100) <= prof.chance \
                    and self.rng.randint(1, 100) > clamp(r, 0, 90):
                inflict(t, prof.condition, 3, 1, actor, self._ev)

    # ----------------------------------------------------------------- magic
    def _targets(self, actor: Actor, sp: Spell, power: int, wanted) -> list[Actor]:
        foes, allies = self.foes_of(actor), self.allies_of(actor)
        if sp.target in ("self", "none"):
            return [actor]
        if sp.target == "party":
            return [a for a in allies.actors if a.alive and not a.fled]
        if sp.target == "ally":
            if isinstance(wanted, Actor):
                return [wanted]
            pool = allies.actors
            if sp.kind == "resurrect":
                dead = [a for a in pool if not a.alive]
                return dead[:1]
            hurt = sorted((a for a in pool if a.alive), key=lambda a: a.hp / a.max_hp)
            return hurt[:1]
        if sp.target == "all":
            return foes.standing
        if isinstance(wanted, Actor):
            group = next((g for g in self.side_of(wanted).groups if wanted in g), [wanted])
            first = wanted
        else:
            groups = foes.live_groups()
            if not groups:
                return []
            group = groups[clamp(wanted if isinstance(wanted, int) else 0, 0, len(groups) - 1)]
            first = None
        live = [t for t in group if t.in_fight]
        if not live:
            return []
        if sp.target == "one":
            return [first if first in live else self.rng.choice(live)]
        if sp.target == "groupN":
            self.rng.shuffle(live)
            if first in live:
                live.remove(first)
                live.insert(0, first)
            return live[: 2 + power]
        return live     # group, cloud

    def _cast(self, actor: Actor, action: Cast, free: bool = False, power: int | None = None) -> None:
        sp = get_spell(action.spell) if isinstance(action.spell, str) else action.spell
        power = power or action.power
        if not free:
            if actor.has(R.SILENCED) and actor.legend("oratory") < 2 and not actor.mixes(sp):
                return self._say("lost", actor, text=f"{actor.name} cannot speak the spell.", detail=R.SILENCED)
            power = min(power, actor.max_power(sp))
            if power < 1:
                return self._say("lost", actor, text=f"{actor.name} lacks the power for {sp.name}.")
        targets = self._targets(actor, sp, power, action.target)
        if sp.hostile and not targets:
            return self._say("wait", actor, text=f"{actor.name} finds no target.")
        splash = ()
        if not free and sp.target in ("group", "groupN") and "splash" in actor.spell_mods(sp):
            groups = self.foes_of(actor).live_groups()
            i = next((i for i, g in enumerate(groups) if targets and targets[0] in g), 0)
            splash = tuple(t for t in (groups[(i + 1) % len(groups)] if len(groups) > 1 else ()) if t.in_fight)
        self._ev += cast(actor, sp, power, targets, self.rng, self.rules, free=free, encounter=self, splash=splash)
        if sp.hostile:
            actor.cure(R.HIDDEN)

    def _spell_hook(self, caster: Actor, sp: Spell, power: int, targets: list[Actor], ev: list) -> None:
        """Effects that need the battlefield: clouds, summons, purification."""
        if sp.kind == "cloud":
            if not targets:
                return
            side = self.side_of(targets[0])
            group = next(g for g in side.groups if targets[0] in g)
            turns = 2 + power + caster.spell_mods(sp).get("cloud", 0)
            side.clouds.append(Cloud(sp, power, caster, group, turns))
            ev.append(Event("cloud", caster, None, turns, f"A cloud of {sp.name} settles."))
            self._cloud_tick(side.clouds[-1], ev)
        elif sp.kind == "purify":
            side = self.allies_of(caster)
            n = len(side.clouds)
            side.clouds.clear()
            ev.append(Event("purify", caster, None, n, "The air clears." if n else "The air is already clear."))
        elif sp.kind == "summon":
            side = self.allies_of(caster)
            if any(a.summoned and a.in_fight for a in side.actors):      # manual: one summoned group at a time
                ev.append(Event("no_effect", caster, None, text="The summoned ally is still here; nothing more answers."))
                return
            level = max(1, sp.params["level_per_power"] * power)
            kinds = sp.params.get("kinds", ("monster",))
            name = {"illusion": "Illusion", "construct": "Homunculus", "elemental": "Elemental"}.get(kinds[0], "Summoned Creature")
            m = MonsterTemplate.derive("summoned_" + kinds[0], level, kinds, name=name, toughness=1.0).spawn(self.rng)
            m.summoned = True
            (side.live_groups() or side.groups)[0].append(m)
            ev.append(Event("summon", caster, m, level, f"{m.name} appears at {caster.name}'s side."))

    def _cloud_tick(self, cloud: Cloud, ev: list) -> None:
        sp, p = cloud.spell, cloud.spell.params
        for t in [t for t in cloud.group if t.in_fight]:
            if p.get("kill"):
                r = clamp(55 + t.resist(sp.realm) - 4 * cloud.power, 5, 97)
                if self.rng.randint(1, 100) > r:
                    kill(t, cloud.caster, ev, f"dies in the {sp.name}", self.rng, self.rules)
                continue
            dmg = Dice.parse(p["dice"]).roll(self.rng, cloud.power)
            r = t.resist(sp.realm)
            if r >= 100:
                continue
            if self.rng.randint(1, 100) <= clamp(r, 0, 90):
                dmg = (dmg + 1) // 2
            if dmg:
                ev.append(Event("spell_damage", cloud.caster, t, dmg, f"{t.name} takes {dmg} from the {sp.name}.", sp.key))
                apply_damage(t, dmg, cloud.caster, ev, self.rng)
            if p.get("stamina") and t.alive:
                t.spend_stamina(Dice.parse(p["stamina"]).roll(self.rng, cloud.power))
            if p.get("condition") and t.alive and self.rng.randint(1, 100) <= p.get("chance", 100) \
                    and self.rng.randint(1, 100) > clamp(t.resist(sp.realm), 0, 90):
                inflict(t, p["condition"], 4, cloud.power, cloud.caster, ev)

    def _use(self, actor: Actor, action: UseItem) -> None:
        inv = getattr(actor, "inventory", [])
        it = action.item
        if isinstance(it, str):
            it = next((i for i in inv if i.key == it), None)
        if it is None or it not in inv or not it.usable_in_battle:
            return self._say("lost", actor, text=f"{actor.name} fumbles with the pack.")
        if not it.spell:
            target = action.target if isinstance(action.target, Actor) else actor
            self._say("use", actor, target, text=f"{actor.name} uses {it.name}.", detail=it.key)
            wear_out(actor, it, self.rng, self._ev)
            self._ev += item_effect(actor, it, [target])
            return
        sp = get_spell(it.spell)
        if it.kind == "instrument":
            if "songs" not in actor.abilities:
                return self._say("lost", actor, text=f"{actor.name} cannot play the {it.name}.")
            ok = self.rng.randint(1, 100) <= play_chance(actor)
            if not ok:
                return self._say("fizzle", actor, text=f"{actor.name} plays a sour note.")
            if self.is_worthy_fight(actor):
                actor.use_skill("music", self.rng, self.rules)
        elif it.kind == "scroll":
            if self.rng.randint(1, 100) > read_chance(actor, sp):
                inv.remove(it)
                return self._say("fizzle", actor, text=f"{actor.name} misreads the {it.name}.")
        self._say("use", actor, text=f"{actor.name} uses {it.name}.", detail=it.key)
        wear_out(actor, it, self.rng, self._ev)
        self._cast(actor, Cast(sp, item_power(actor, it, self.rules), action.target), free=True)

    def _spare_weapons(self, actor: Actor) -> list[Item]:
        """Weapons in the pack the character could draw now, best first."""
        if not actor.is_character:
            return []
        pool = [it for it in dict.fromkeys(actor.inventory) if it.kind == "weapon" and actor.can_use(it)
                and (not it.ammo or actor.shots_left(it))]
        pool += [it for it, n in actor.stacks() if it.kind == "weapon" and actor.can_use(it)
                 and it is not actor.equipment["weapon"]]
        foes = self.foes_of(actor).standing
        near = min((self.distance(actor, t) for t in foes), default=R.SHORT)
        return sorted(pool, key=lambda it: (it.reach < near, -(it.damage.mean + it.bonus)))

    def _equip(self, actor: Actor, action: Equip) -> None:
        it = action.item
        if isinstance(it, str):
            it = next((i for i in list(actor.inventory) + [s for s, _ in actor.stacks()] if i.key == it), None)
        try:
            if it is None or not (it in actor.inventory or actor.count(it.key)):
                raise ValueError
            if it.kind == "ammo":
                actor.load_ammo(it.key)
            else:
                actor.equip(it, action.slot)
        except ValueError as err:
            return self._say("lost", actor, text=str(err) or f"{actor.name} fumbles with the pack.")
        self._say("equip", actor, text=f"{actor.name} readies the {it.name}.", detail=it.key)

    # ---------------------------------------------------------- other actions
    def _hide(self, actor: Actor, opening: bool = False) -> None:
        """Hide, as an action or (``opening``) before the fight. Rungs of the ladder: ``Character.stealth``."""
        rung = getattr(actor, "stealth", -1)
        if not opening and rung < IN_COMBAT:
            return self._say("lost", actor, text=f"{actor.name} finds no cover.")
        chance = 25 + actor.skill("ninjutsu") // 2 + actor.level * 2 + 2 * (actor.attr("spd") - 10) \
            + actor.dao_mod("hide")
        if not opening and rung >= HIDE_AND_STRIKE and self._pick_target(actor, None, R.SHORT):
            self._attack(actor, Attack())                # a grandmaster strikes and is gone in one move ...
            chance = min(chance, 95) - self.rules.vanish_penalty        # ... which is harder than hiding alone
            if not actor.can_act:
                return
        chance = clamp(chance, 5, 95)
        if self.rng.randint(1, 100) > chance:
            if not opening:
                self._say("lost", actor, text=f"{actor.name} fails to hide.")
        else:
            actor.add_condition(R.HIDDEN, 4)
            self._say("hide", actor, text=f"{actor.name} slips into the shadows.")
            if actor.branch("ninjutsu") == "ghost":
                mates = [a for a in self.side_of(actor).standing if a is not actor and not a.has(R.HIDDEN) and a.can_act]
                if mates:
                    mate = min(mates, key=lambda a: a.hp / a.max_hp)
                    mate.add_condition(R.HIDDEN, 4)
                    self._say("hide", actor, mate, text=f"{actor.name} draws {mate.name} into the shadows.")

    @staticmethod
    def _breath_price(actor: Actor) -> int:
        return 8 + actor.level // 2

    def _can_breathe(self, actor: Actor) -> bool:
        return ("breath_acid" in actor.abilities or actor.gift("breath") > 0) and actor.stamina > 8

    def _breathe(self, actor: Actor, action: Breathe) -> None:
        dragon = actor.gift("breath")
        if "breath_acid" not in actor.abilities and not dragon:
            return self._say("lost", actor, text=f"{actor.name} has no breath weapon.")
        if dragon == 3 and not actor.has("beast_shape"):
            actor.add_condition("beast_shape", R.PERMANENT)
            self._say("gift", actor, text=f"{actor.name} takes the shape of a dragon!", detail="dragon")
        prof = AttackProfile("breath", Dice(1 + actor.level // 2, 4, 0), "breath", realm="air" if dragon else "earth", area=True,
                             reach=R.LONG, condition=R.SLOWED if dragon > 1 else None, chance=BREATH_SLOWS)
        exhausted = actor.spend_stamina(self._breath_price(actor))
        self._area_attack(actor, prof, action.target)
        if exhausted:
            self._say("exhausted", actor, text=f"{actor.name} collapses from exhaustion.")

    def _dispel(self, actor: Actor, action: Dispel) -> None:
        if "dispel" not in actor.abilities:
            return self._say("lost", actor, text=f"{actor.name} has no power over the undead.")
        self._say("dispel", actor, text=f"{actor.name} calls on the divine to dispel the undead.")
        for t in [t for t in self._group(actor, action.target) if t.in_fight]:
            if "undead" not in t.kinds:
                continue
            chance = clamp(50 + 5 * (actor.level - t.level) + actor.attr("pie"), 5, 95)
            if self.rng.randint(1, 100) <= chance:
                kill(t, actor, self._ev, "crumbles to dust", self.rng, self.rules)
            else:
                self._say("resist", actor, t, text=f"{t.name} resists.")

    def tameable(self, actor: Actor, group: list[Actor]) -> list[Actor]:
        """The foes of a group that ``actor`` could win over now, the most willing first."""
        if self.home is None or actor not in self.members or actor.is_beast or actor.has(R.CHARMED) or self.home.beast_room <= len(self.tamed):
            return []
        return sorted((t for t in group if taming_chance(actor, t)), key=lambda t: -taming_chance(actor, t))

    def _tame(self, actor: Actor, action: Tame) -> None:
        wanted = action.target
        group = next((g for g in self.monsters.groups if wanted in g), []) if isinstance(wanted, Actor) else self._group(actor, wanted)
        foe = next(iter(self.tameable(actor, group)), None)
        if foe is None:
            return self._say("lost", actor, text=f"{actor.name} finds no beast that would listen.")
        if self.rng.randint(1, 100) > taming_chance(actor, foe):
            return self._say("lost", actor, foe, text=f"{actor.name} speaks to {foe.name}, but it bares its teeth.", detail="tame")
        foe.fled = True
        self.tamed.append((actor, foe))
        self._say("tame", actor, foe, text=f"{foe.name} lowers its head before {actor.name}. It is tamed!")

    def _lead_home(self) -> list:
        """The tamed beasts join the party, unless it has fallen."""
        out = []
        for tamer, foe in self.tamed if self.winner != "monsters" else ():
            beast = spirit_beast(tame_kind(foe).key, tamer, seed=self.rng.getrandbits(32), level=min(tamer.level, foe.level), rules=self.rules)
            if self.home.welcome(beast):
                out.append(beast)
                where = "walks with the party from now on" if beast in self.home.members else "rests in the beast pouch"
                self._say("tamed", tamer, text=f"{beast.name}, {an(f'{beast.age} {beast.kind.name}')} of level {beast.level}, {where}.")
        return out

    def _flee(self, actor: Actor) -> None:
        if self.side_of(actor) is not self.party:
            actor.fled = True
            return self._say("flee", actor, text=f"{actor.name} runs away.")
        if self._fled_round == self.round_no:
            return                                      # the party runs together: one try a round
        self._fled_round = self.round_no
        chance = self.flee_chance(self._runners)
        chasers = self.pursuers()
        if self.rng.randint(1, 100) <= chance:
            self.winner = "fled"
            self._say("flee", actor, text="The party escapes.")
            self._finish()
        else:
            self.flee_tries += 1
            who = max(chasers or self._able_foes(), key=lambda t: t.attr("spd"))
            self._say("lost", actor, text=f"The party runs, but {who.name} {'keeps up' if chasers else 'bars the way'}.",
                      detail="chased")
            if not (self.ambushed and self.round_no == 1):
                self._attack(who, Attack(), free=True)

    def _able_foes(self) -> list[Actor]:
        return [t for t in self.monsters.standing if t.can_act]

    def _fitness(self, actors) -> float:
        """Share of their hit points these still have, the fallen counted as 0."""
        actors = [a for a in actors if not a.summoned]
        return sum(max(0, a.hp) for a in actors if a.alive) / max(1, sum(a.max_hp for a in actors))

    def would_follow(self, foe: Actor) -> bool:
        """Whether a foe goes after the party if it runs now, by its nature (``worldgen.data.behavior``)."""
        if not isinstance(foe, Monster) or foe.summoned or self.foes_stay:
            return False
        nature, r = foe.template.nature, self.rules
        if nature in (STALKER, TIMID):
            return nature == STALKER
        fit = self._fitness(next(g for g in self.monsters.groups if foe in g))
        if nature == TERRITORIAL:
            return fit >= r.territory_fit
        return fit >= r.follow_fit and self._fitness(self.members) <= r.follow_low

    def pursuers(self) -> list[Actor]:
        """The foes who would go after the party if it ran now: the hunters if there are any, else all who follow."""
        able = [t for t in self._able_foes() if self.would_follow(t)]
        return [t for t in able if t.template.nature == STALKER] or able

    def flee_chance(self, runners: int | None = None) -> int:
        """Percent chance that the party gets away this round if ``runners`` of it run (None: everyone who can).
        Where nobody follows it is easy. For the others speed, level and numbers count, and every
        failed try brings the party closer to safety. It also costs a free attack by the foe that keeps up."""
        r = self.rules
        if not self._able_foes():
            return 100
        able = [m for m in self.party.standing if m.can_act and not m.summoned]
        chasers = self.pursuers()
        hunted = bool(chasers) and chasers[0].template.nature == STALKER
        chance = (r.flee_hunted if hunted else r.flee_followed if chasers else r.flee_let_go) + r.flee_again * self.flee_tries
        if chasers and able:
            def mean(actors, value):
                return sum(map(value, actors)) / len(actors)
            chance += r.flee_speed * (mean(able, lambda a: a.attr("spd")) - mean(chasers, lambda a: a.attr("spd")))
            chance += r.flee_level * min(0, self.party_level - mean(chasers, lambda a: a.level))
            chance -= r.flee_outnumbered * max(0, len(chasers) - len(self.members))
        chance += 20 * any(a.branch("ninjutsu") == "ghost" for a in able)
        if runners is not None:
            chance -= r.flee_rearguard * max(0, len(able) - runners)
        return round(clamp(chance, 5, 95))

    # ----------------------------------------------------------- end of round
    def _end_of_round(self) -> None:
        rng = self.rng
        for side in (self.party, self.monsters):
            for cloud in list(side.clouds):
                cloud.turns -= 1
                if cloud.turns <= 0:
                    side.clouds.remove(cloud)
                    self._say("cloud_gone", text=f"The {cloud.spell.name} disperses.")
                else:
                    self._cloud_tick(cloud, self._ev)
        self._lose_heart()
        for a in self.party.actors + self.monsters.actors:
            if not a.alive or a.fled:
                continue
            if isinstance(a, Monster) and a.template.resolve:
                for cond in SHACKLES:
                    if a.has(cond) and rng.randint(1, 100) <= a.template.resolve:
                        a.cure(cond)
                        self._say("recover", a, text=f"{a.name} throws it off and is no longer {cond}.", detail=cond)
            if a.has(R.POISONED):
                dmg = Dice.parse(self.rules.poison_tick).roll(rng) + a.strength(R.POISONED) - 1
                self._say("poison", None, a, dmg, f"{a.name} suffers {dmg} from poison.")
                apply_damage(a, dmg, None, self._ev, rng)
            n = a.regen() if a.alive else 0
            if n > 0 and a.hp < a.max_hp:
                a.heal(n)
            elif n < 0:
                self._say("drain", None, a, -n, f"{a.name} is drained of {-n} by a curse.")
                apply_damage(a, -n, None, self._ev, rng)
            if a.is_character and a.can_act:
                self._gifts(a)
            if a.alive and a.summoned and "illusion" in a.kinds and rng.random() < 0.15:
                a.fled = True
                self._say("vanish", a, text=f"{a.name} fades away.")
            for cond in a.tick_conditions():
                if cond in R.AILMENTS:
                    self._say("recover", a, text=f"{a.name} is no longer {cond}.", detail=cond)
        self._notice()

    def _gifts(self, a: Actor) -> None:
        """What the blood of a character does by itself at the end of each round."""
        rng = self.rng
        if (grace := a.gift("grace")):
            hurt = [m for m in self.allies_of(a).standing if m.hp < m.max_hp and not m.summoned]
            if hurt:
                worst = min(hurt, key=lambda m: m.hp / m.max_hp)
                worst.heal(1 + a.level // (24, 16, 10)[grace - 1])
        if (light := a.gift("sunlight")) and (group := next(iter(self.foes_of(a).live_groups()), None)):
            foes = [t for t in group if t.in_fight]
            undead = [t for t in foes if "undead" in t.kinds]
            if undead:
                t, dmg = rng.choice(undead), Dice(light, 6, a.level // 2).roll(rng)
                self._say("spell_damage", a, t, dmg, f"The light of {a.name} burns {t.name} for {dmg}.", "sunlight")
                apply_damage(t, dmg, a, self._ev, rng)
            seeing = [t for t in foes if t.alive and not t.has(R.BLINDED)]
            if seeing and rng.randint(1, 100) <= SUNLIGHT[light]:
                t = rng.choice(seeing)
                if rng.randint(1, 100) > clamp(t.resist("divine"), 0, 90):
                    inflict(t, R.BLINDED, 3, 1, a, self._ev)
        if (breath := a.gift("breathing")):
            a.restore_stamina(breath * (1 + a.level // 10))
            thirsty = [p for p in a.sp.values() if p[0] < p[1]]
            if thirsty and rng.randint(1, 100) <= (35, 60, 100)[breath - 1]:
                pool = rng.choice(thirsty)
                pool[0] = min(pool[1], pool[0] + 1 + a.level // 15)

    def _notice(self) -> None:
        """Beasts with a scent, the undead and bosses may find a hidden character."""
        keen = [t for t in self.monsters.standing if t.can_act and (t.deathless or KEEN_SENSES & t.kinds)]
        for m in self.party.standing if keen else ():
            if m.has(R.HIDDEN):
                chance = max(self.rules.notice_base + self.rules.notice_boss * t.deathless
                             + self.rules.notice_per_level * (t.level - m.level) for t in keen) - m.skill("ninjutsu") // 5
                if self.rng.randint(1, 100) <= clamp(chance, 0, 75):
                    m.cure(R.HIDDEN)
                    self._say("noticed", None, m, text=f"{m.name} is noticed.")

    # --------------------------------------------------------------------- AI
    def auto_action(self, actor: Actor):
        """A sensible action: used for monsters and for characters without orders."""
        rng = self.rng
        if not actor.can_act:
            return Defend()
        if isinstance(actor, Monster) and actor.template.nature == TIMID and not actor.deathless and not actor.summoned \
                and not actor.has(R.CHARMED) and rng.randint(1, 100) <= self.rules.timid_flight[actor.hp < actor.max_hp]:
            return Flee()
        allies = [a for a in self.allies_of(actor).actors if a.alive and not a.fled]
        if isinstance(actor, Monster) and actor.template.rally and rng.random() < RALLY_CHANCE:
            command = self._command_for(actor)
            if command:
                return Rally(command)
        spells = [] if actor.has(R.SILENCED) and actor.legend("oratory") < 2 else [s for s in actor.castable() if s.combat and actor.max_power(s) > 0]
        profiles = actor.attack_profiles(self.rules)
        can_hit = any(self.reachable(actor, p.reach) for p in profiles)
        foes = self.foes_of(actor)
        groups = foes.live_groups()
        # 1. keep people alive
        hurt = [a for a in allies if a.hp <= a.max_hp * 0.4]
        if hurt:
            heals = [s for s in spells if s.kind == "heal"]
            if heals:
                worst = min(hurt, key=lambda a: a.hp / a.max_hp)
                many = [s for s in heals if s.target == "party"] if len(hurt) >= 3 else []
                s = (many or [h for h in heals if h.target == "ally"] or heals)[0]
                return Cast(s, min(actor.max_power(s), 1 + (worst.max_hp - worst.hp) // 8), worst)
            if actor.is_character and actor.hp <= actor.max_hp * 0.4:
                potions = [i for i in actor.inventory if i.spell == "heal_wounds" and i.kind == "potion"]
                if potions:     # the smallest that closes the wound, else the strongest
                    need = actor.max_hp - actor.hp
                    enough = [i for i in potions if i.power * 4.5 >= need]
                    return UseItem(min(enough, key=lambda i: i.power) if enough
                                   else max(potions, key=lambda i: i.power), actor)
        if actor.is_character:
            for cond, name in ((R.PARALYZED, "cure_paralysis"), (R.STONED, "cure_stone"), (R.POISONED, "cure_poison")):
                sick = [a for a in allies if a.has(cond)]
                s = next((s for s in spells if s.key == name), None)
                if sick and s:
                    return Cast(s, min(actor.max_power(s), max(1, sick[0].strength(cond))), sick[0])
        if actor.gift("breath") and groups and actor.stamina > max(actor.max_stamina // 3, self._breath_price(actor)):
            sizes = [sum(t.in_fight for t in g) for g in groups]
            shape = actor.gift("breath") == 3 and not actor.has("beast_shape")
            if shape or max(sizes) >= 3 and rng.random() < 0.7 or not can_hit:
                return Breathe(sizes.index(max(sizes)))
        # 2. offensive magic: casters prefer it, fighters only when they cannot reach
        caster_type = not actor.is_character or actor.cls.fighting < 0.65
        want_magic = spells and (not can_hit or (rng.random() < (0.75 if actor.is_character else 0.3) and caster_type))
        if want_magic and groups:
            sizes = [sum(t.in_fight for t in g) for g in groups]
            big = max(range(len(groups)), key=lambda i: sizes[i])
            total = sum(sizes)
            hostile = [s for s in spells if s.hostile and s.kind in ("damage", "drain", "condition", "cloud", "kill")
                       and not (s.params.get("kinds") and not any(set(s.params["kinds"]) & t.kinds for t in foes.standing))]
            if hostile:
                def worth(s):
                    reach_ = {"one": 1, "group": sizes[big], "groupN": min(sizes[big], 3), "cloud": sizes[big] * 1.5,
                              "all": total}[s.target]
                    base = Dice.parse(s.params["dice"]).mean if "dice" in s.params else 4
                    return reach_ * base * (0.8 + 0.4 * rng.random())
                s = max(hostile, key=worth)
                limit = actor.max_power(s)
                # do not empty the realm on one spell
                thrifty = max(1, min(limit, 1 + actor.spell_points(s.realm) // (s.cost * 3)))
                target = big if s.target != "one" else min(foes.standing, key=lambda t: t.hp)
                return Cast(s, thrifty, target)
            if actor.is_character and self.round_no <= 2:
                buff = next((s for s in spells if s.kind in ("buff", "ward") and s.target == "party"
                             and not any(a.has(s.params.get("condition", "ward:" + s.params.get("against", ""))) for a in allies)), None)
                if buff:
                    return Cast(buff, 1)
        if actor.is_character:
            w = actor.equipment["weapon"]
            dry = (w is not None and actor.shots_left(w) == 0) or (w is None and "unarmed" not in actor.abilities)
            if dry or not can_hit:
                spare = [it for it in self._spare_weapons(actor)
                         if any(self.distance(actor, t) <= it.reach for t in foes.standing)]
                if spare and (dry or spare[0].reach > (w.reach if w else R.SHORT)):
                    return Equip(spare[0])
            if caster_type and not spells and actor.spells:
                nectar = next((i for i in actor.inventory if i.effect == "mana"), None)
                if nectar and sum(p[1] - p[0] for p in actor.sp.values()) >= 4 * nectar.power:
                    return UseItem(nectar, actor)
        if can_hit:
            return Attack()
        if actor.is_character:
            bomb = next((i for i in actor.inventory if i.spell and get_spell(i.spell).hostile
                         and i.kind in ("bomb", "wand")), None)
            if bomb:
                return UseItem(bomb, 0)
            if "breath_acid" in actor.abilities and actor.stamina > actor.max_stamina // 2:
                return Breathe(0)
        if spells and groups and not actor.is_character:
            s = rng.choice(spells)
            return Cast(s, 1, 0)
        return Defend()


def PERMANENT_OR(cond: str, rng) -> int:
    return R.PERMANENT if cond in (R.STONED, R.DISEASED) else 6 if cond == R.POISONED else rng.randint(2, 4)


def _verb(mode: str) -> str:
    return {"swing": "swings", "thrust": "thrusts", "bash": "bashes", "melee": "flails", "throw": "throws",
            "shoot": "shoots", "punch": "punches", "kick": "kicks", "lash": "lashes", "bite": "bites",
            "claw": "claws", "sting": "stings", "touch": "touches"}.get(mode, "attacks")


def encounter_from_creatures(party, creatures, seed=0, rules: Rules | None = None, **kw) -> Encounter:
    """Start a fight against placed creatures of the fauna stage.

    ``creatures``: species (``worldgen.data.fauna.Creature``), species keys, or placed
    individuals (``worldgen.model.Creature`` with ``species``/``level``). Individuals of
    the same species and aspect form one group; a (species, count) pair spawns that many.
    """
    rng = py_rng("spawn", seed)
    by_key = None
    groups: dict[str, list[Monster]] = {}
    for c in creatures:
        count = 1
        if isinstance(c, tuple):
            c, count = c
        if isinstance(c, str) or getattr(c, "species", None):
            if by_key is None:
                from ..data import fauna
                by_key = fauna.BY_KEY
            species = by_key[c if isinstance(c, str) else c.species]
            level = getattr(c, "level", None) or species.level
            tpl = MonsterTemplate.from_creature(species, level=level) if level != species.level else MonsterTemplate.from_creature(species)
            tpl = varied(tpl, getattr(c, "aspect", ""))
        else:
            tpl = c if isinstance(c, MonsterTemplate) else MonsterTemplate.from_creature(c)
        g = groups.setdefault((tpl.key, tpl.aspect), [])
        for _ in range(count):
            g.append(tpl.spawn(rng))
    for g in groups.values():
        if len(g) > 1:
            for i, m in enumerate(g):
                m.name = f"{m.template.name} {i + 1}"
    return Encounter(party, list(groups.values()), seed=seed, rules=rules, **kw)
