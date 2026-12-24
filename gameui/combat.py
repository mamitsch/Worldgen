"""Turn-based combat as the UI runs it, in the manner of Wizardry: every character gets an
order, then the round plays out. No pygame in here.

``Battle`` is the flow the screen drives (whose turn it is to receive an order, targets,
resolving, the end). The dice are behind ``Encounter``. ``PlaceholderEncounter`` is a
deliberately small stand-in so the screen can be used; the real rules come from the
character and combat system and replace it by implementing the same four members.
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field

from worldgen.data import fauna as F

from .party import Character

FIGHT, PARRY, SPELL, USE, RUN = "fight", "parry", "spell", "use", "run"
VERBS = (FIGHT, PARRY, SPELL, USE, RUN)
ONGOING, WON, LOST, FLED = "ongoing", "won", "lost", "fled"


def nice(key: str) -> str:
    return key.replace("_", " ")


@dataclass
class Monster:
    hp: int
    hp_max: int
    source: object = None            # the worldgen Creature it stands for, so the map can forget it once slain

    @property
    def alive(self) -> bool:
        return self.hp > 0


@dataclass
class MonsterGroup:
    species: str
    kind: str
    level: int
    members: list[Monster] = field(default_factory=list)
    flying: bool = False

    @property
    def alive(self) -> list[Monster]:
        return [m for m in self.members if m.alive]

    @property
    def name(self) -> str:
        n = len(self.alive)
        label = nice(self.species).title()
        return f"{n} {label}{'s' if n != 1 and not label.endswith('s') else ''}"


@dataclass
class Order:
    verb: str
    target: int = 0                  # index of the monster group
    spell: int = 0                   # index into the character's spells
    item: int = 0                    # index into the character's inventory

    def label(self, character: Character) -> str:
        if self.verb == FIGHT:
            return f"Fight group {self.target + 1}"
        if self.verb == SPELL and character.spells:
            return character.spells[min(self.spell, len(character.spells) - 1)].name
        if self.verb == USE and character.inventory:
            return "Use " + character.inventory[min(self.item, len(character.inventory) - 1)].name
        return self.verb.capitalize()


def group_creatures(creatures: list) -> list[MonsterGroup]:
    """One group per species, strongest in front, at most four groups as on the Wizardry screen."""
    groups: dict[str, MonsterGroup] = {}
    for c in creatures:
        species = F.BY_KEY.get(c.species)
        g = groups.setdefault(c.species, MonsterGroup(c.species, c.kind, c.level,
                                                      flying=bool(species and species.medium == F.AIR)))
        if len(g.members) < 9:
            g.members.append(Monster(0, 0, c))
    return sorted(groups.values(), key=lambda g: -g.level)[:4]


class PlaceholderEncounter:
    """Stand-in dice, NOT the game's rules: enough for the screen to play a fight from start to end."""

    def __init__(self, party: list[Character], groups: list[MonsterGroup], seed: int = 0):
        self.party, self.groups = party, groups
        self.rng = random.Random(seed)
        self.state = ONGOING
        self.round = 0
        self.xp = 0
        for g in groups:
            for m in g.members:
                m.hp = m.hp_max = 3 + g.level * 4 + self.rng.randint(0, g.level * 2)

    def verbs(self, character: Character) -> tuple[str, ...]:
        return VERBS if character.spells else tuple(v for v in VERBS if v != SPELL)

    def _foes(self) -> list[tuple[MonsterGroup, Monster]]:
        return [(g, m) for g in self.groups for m in g.alive]

    def _hurt(self, group: MonsterGroup, monster: Monster, damage: int, events: list[str]) -> None:
        monster.hp = max(0, monster.hp - damage)
        if not monster.alive:
            self.xp += group.level * 40
            events.append(f"The {nice(group.species)} dies.")

    def _character_acts(self, c: Character, order: Order, events: list[str]) -> None:
        live = [g for g in self.groups if g.alive]
        if order.verb == PARRY:
            events.append(f"{c.name} parries.")
        elif order.verb == RUN:
            if self.rng.random() < 0.5:
                self.state = FLED
                events.append(f"{c.name} finds a gap and the party runs.")
            else:
                events.append(f"{c.name} tries to run, but the way is blocked.")
        elif order.verb == USE and c.inventory:
            item = c.inventory[min(order.item, len(c.inventory) - 1)]
            if item.heal:
                healed = min(item.heal, c.hp_max - c.hp)
                c.hp += healed
                item.qty -= 1
                if item.qty <= 0:
                    c.inventory.remove(item)
                events.append(f"{c.name} uses a {item.name} and regains {healed} hit points.")
            else:
                events.append(f"{c.name} fumbles with the {item.name}.")
        elif order.verb == SPELL and c.spells:
            spell = c.spells[min(order.spell, len(c.spells) - 1)]
            pool = c.spell_points.get(spell.realm, [0, 0])
            if pool[0] < spell.cost:
                events.append(f"{c.name} tries {spell.name} but lacks the {spell.realm} points.")
                return
            pool[0] -= spell.cost
            if spell.heal:
                target = min((p for p in self.party if p.alive), key=lambda p: p.hp / p.hp_max)
                healed = min(spell.heal, target.hp_max - target.hp)
                target.hp += healed
                events.append(f"{c.name} casts {spell.name}: {target.name} regains {healed} hit points.")
            elif live:
                g = self.groups[order.target] if self.groups[order.target].alive else live[0]
                events.append(f"{c.name} casts {spell.name} at the {nice(g.species)}s.")
                for m in g.alive:
                    self._hurt(g, m, self.rng.randint(1, 3 + spell.level * 3), events)
        elif live:
            g = self.groups[order.target] if self.groups[order.target].alive else live[0]
            m = g.alive[0]
            if self.rng.random() < min(0.95, max(0.2, 0.65 + 0.04 * (c.level - g.level))):
                damage = self.rng.randint(2, 5 + c.level * 2) + max(0, (c.attributes.get("Strength", 10) - 10) // 2)
                events.append(f"{c.name} hits the {nice(g.species)} for {damage}.")
                self._hurt(g, m, damage, events)
            else:
                events.append(f"{c.name} misses the {nice(g.species)}.")

    def _monster_acts(self, g: MonsterGroup, parrying: set[int], events: list[str]) -> None:
        targets = [i for i, c in enumerate(self.party) if c.alive]
        if not targets:
            return
        i = self.rng.choice(targets[:3] if not g.flying and len(targets) > 3 and self.rng.random() < 0.7 else targets)
        c = self.party[i]
        chance = 0.5 + 0.04 * (g.level - c.level) - (0.3 if i in parrying else 0.0)
        if self.rng.random() < min(0.9, max(0.1, chance)):
            damage = self.rng.randint(1, 2 + g.level * 2)
            c.hp = max(0, c.hp - damage)
            events.append(f"The {nice(g.species)} hits {c.name} for {damage}." + (f" {c.name} falls!" if not c.alive else ""))
        else:
            events.append(f"The {nice(g.species)} misses {c.name}.")

    def resolve(self, orders: dict[int, Order]) -> list[str]:
        """Play one round. Returns what happened, in order."""
        self.round += 1
        events: list[str] = []
        parrying = {i for i, o in orders.items() if o.verb == PARRY}
        turns = [(self.party[i].attributes.get("Speed", 10) + self.rng.random() * 6, 0, i) for i in orders]
        turns += [(8 + g.level + self.rng.random() * 6, 1, (g, m)) for g, m in self._foes()]
        for _speed, side, who in sorted(turns, key=lambda t: -t[0]):
            if self.state != ONGOING:
                break
            if side == 0:
                if self.party[who].alive:
                    self._character_acts(self.party[who], orders[who], events)
            elif who[1].alive:
                self._monster_acts(who[0], parrying, events)
            if not self._foes():
                self.state = WON
            elif not any(c.alive for c in self.party):
                self.state = LOST
        return events


class Battle:
    """What the combat screen drives: orders for one character after the other, then the round."""

    def __init__(self, party: list[Character], encounter):
        self.party = party
        self.encounter = encounter
        self.orders: dict[int, Order] = {}
        self.pending: Order | None = None        # an order that still needs its target
        self.events: list[str] = []              # what the last round produced

    @property
    def groups(self) -> list[MonsterGroup]:
        return self.encounter.groups

    @property
    def state(self) -> str:
        return self.encounter.state

    @property
    def current(self) -> int | None:
        """The character who is to receive an order now."""
        if self.state != ONGOING:
            return None
        return next((i for i, c in enumerate(self.party) if c.alive and i not in self.orders), None)

    def verbs(self) -> tuple[str, ...]:
        i = self.current
        return self.encounter.verbs(self.party[i]) if i is not None else ()

    def live_groups(self) -> list[int]:
        return [i for i, g in enumerate(self.groups) if g.alive]

    def choose(self, verb: str, spell: int = 0, item: int = 0) -> list[str]:
        """Give the current character an order. Fight and attack spells ask for a target if there is a choice."""
        i = self.current
        if i is None or verb not in self.verbs():
            return []
        c = self.party[i]
        order = Order(verb, spell=spell, item=item)
        needs_target = verb == FIGHT or (verb == SPELL and c.spells and not c.spells[min(spell, len(c.spells) - 1)].heal)
        live = self.live_groups()
        if needs_target and len(live) > 1:
            self.pending = order
            return []
        order.target = live[0] if live else 0
        return self._accept(i, order)

    def target(self, group: int) -> list[str]:
        if self.pending is None or group not in self.live_groups():
            return []
        order, self.pending = self.pending, None
        order.target = group
        return self._accept(self.current, order)

    def back(self) -> None:
        """Drop the pending target choice, or take back the last order given."""
        if self.pending is not None:
            self.pending = None
        elif self.orders:
            self.orders.pop(max(self.orders))

    def _accept(self, i: int, order: Order) -> list[str]:
        self.orders[i] = order
        if self.current is not None:
            return []
        orders, self.orders = self.orders, {}
        self.events = self.encounter.resolve(orders)
        return self.events

    def slain(self) -> list:
        """The worldgen creatures that did not survive."""
        return [m.source for g in self.groups for m in g.members if not m.alive and m.source is not None]
