"""Turn-based combat as the screen runs it, in the manner of Wizardry: every character gets an
order, then the round plays out. No pygame and no dice in here: ``worldgen.rpg`` decides what
is allowed (``Encounter.options``) and what happens (``Encounter.round``).
"""
from __future__ import annotations

from dataclasses import dataclass

from worldgen import rpg
from worldgen.data.behavior import STALKER
from worldgen.data.lore import called
from worldgen.words import plural

FIGHT, PARRY, SPELL, USE, RUN = "fight", "parry", "spell", "use", "run"
HIDE, BERSERK, BREATHE, DISPEL, SWITCH, TAME = "hide", "berserk", "breathe", "dispel", "switch", "tame"
VERBS = (FIGHT, PARRY, SPELL, USE, RUN, SWITCH, HIDE, BERSERK, BREATHE, DISPEL, TAME)
LABELS = {FIGHT: "Fight", PARRY: "Parry", SPELL: "Spell", USE: "Use", RUN: "Run", HIDE: "Hide", BERSERK: "Berserk",
          BREATHE: "Breathe", DISPEL: "Dispel", SWITCH: "Switch", TAME: "Tame"}
ONGOING, WON, LOST, FLED = "ongoing", "won", "lost", "fled"
_STATE = {None: ONGOING, "party": WON, "monsters": LOST, "fled": FLED}
MAX_GROUPS, MAX_PER_GROUP = 4, 9
_DRAWN_KINDS = ("dragon", "demon", "undead", "construct", "elemental", "slime", "humanoid", "outlaw", "animal_person",
                "giant", "animal", "monster")
_AT_GROUP = ("one", "group", "groupN")


@dataclass
class Group:
    """One enemy group as the screen shows it."""
    index: int                      # position in the encounter's list of groups; stays the same all fight
    species: str
    kind: str
    level: int
    flying: bool
    members: list                   # the monsters still in the fight
    aspect: str = ""                # see ``worldgen.data.aspects``
    given: str = ""                 # the name of a unique monster or a boss

    @property
    def name(self) -> str:
        if self.given:
            return self.given
        n, label = len(self.members), called(self.species, self.aspect).title()
        return f"{n} {label if n == 1 else plural(label)}"


@dataclass
class Pending:
    """An order that still needs a choice: the power of a spell, an enemy group, or an ally."""
    verb: str
    label: str
    ask: str                        # "power" | "group" | "ally"
    spell: object = None
    item: object = None
    power: int = 1
    max_power: int = 1
    groups: tuple = ()              # the groups that can be picked
    aim: str = ""                   # whom the order is for, by the rules: "one", "group", "ally", "self", ...


class Battle:
    def __init__(self, party: "rpg.Party", creatures: list, seed: int = 0, dark: bool = False, surprised: bool = False):
        kept, count = [], {}
        for c in creatures:                               # at most four groups of nine, as on the Wizardry screen
            kin = (c.species, getattr(c, "aspect", ""))
            if kin not in count and len(count) >= MAX_GROUPS:
                continue
            if count.get(kin, 0) < MAX_PER_GROUP:
                count[kin] = count.get(kin, 0) + 1
                kept.append(c)
        self.party = party
        self.enc = rpg.encounter_from_creatures(party, kept, seed, award_xp=False, dark=dark, surprised=surprised)
        by_kin = {(g[0].template.key, g[0].template.aspect): g for g in self.enc.monsters.groups}
        seen: dict[tuple, int] = {}
        self.sources = {}                                 # monster uid -> the placed creature it stands for
        for c in kept:
            kin = (c.species, getattr(c, "aspect", ""))
            k = seen.get(kin, 0)
            seen[kin] = k + 1
            foe = by_kin[kin][k]
            self.sources[foe.uid] = c
            foe.hp = max(1, round(foe.max_hp * (1 - getattr(c, "hurt", 0.0))))        # wounds of an earlier fight
        self.orders: dict[int, tuple[str, object]] = {}   # member index -> (label, rules order)
        self.pending: Pending | None = None
        self.habits: dict[int, tuple] = {}                # member index -> what it did last, see ``repeat``
        self.indoors = False                              # fought in a dungeon: no sky, no placed creatures
        self.quest = None                                 # the hunt this fight is about, see ``worldgen.quests``

    @classmethod
    def of(cls, party: "rpg.Party", enc, indoors: bool = True) -> "Battle":
        """A battle over an encounter somebody else has set up, such as a dungeon or a siege."""
        b = cls.__new__(cls)
        enc.award_xp = False                              # the game hands it out, so levels wait for their screen
        b.party, b.enc, b.sources, b.orders, b.pending, b.indoors, b.quest = party, enc, {}, {}, None, indoors, None
        b.habits = {}
        return b

    # -------------------------------------------------------------- state ----
    @property
    def state(self) -> str:
        return _STATE[self.enc.winner]

    @property
    def round(self) -> int:
        return self.enc.round_no

    @property
    def groups(self) -> list[Group]:
        out = []
        for i, g in enumerate(self.enc.monsters.groups):
            live = [m for m in g if m.in_fight]
            if live:
                t = g[0].template
                kind = next((k for k in _DRAWN_KINDS if k in t.kinds), "monster")
                given = t.name if t.name.lower() != called(t.key, t.aspect) else ""
                out.append(Group(i, t.key, kind, t.level, "flying" in t.kinds, live, t.aspect, given))
        return out

    def group(self, index: int) -> Group | None:
        return next((g for g in self.groups if g.index == index), None)

    @property
    def current(self) -> int | None:
        """The member who is to receive an order now. Those who cannot act are passed over."""
        if self.state != ONGOING:
            return None
        return next((i for i, m in enumerate(self.party.members) if i not in self.orders and m.can_act), None)

    def options(self) -> dict:
        i = self.current
        return self.enc.options(self.party.members[i]) if i is not None else {"can_act": False}

    def verbs(self) -> list[str]:
        o = self.options()
        if not o.get("can_act"):
            return []
        have = {FIGHT: bool(o["attack_groups"]), PARRY: True, SPELL: bool(o["spells"]), USE: bool(o["items"]),
                RUN: o["flee"], HIDE: o["hide"], BERSERK: o["berserk"] and bool(o["attack_groups"]),
                BREATHE: o["breathe"], DISPEL: o["dispel"], SWITCH: bool(o.get("equip")), TAME: bool(o["tame"])}
        return [v for v in VERBS if have[v]]

    def run_chance(self) -> int:
        """Percent chance to get away this round if everyone still to be asked runs too."""
        fights_on = sum(not isinstance(a, rpg.Flee) for a in self.orders.values())
        able = sum(m.can_act for m in self.party.members)
        return self.enc.flee_chance(able - fights_on)

    def run_note(self) -> str:
        """Who would come after the party if it ran."""
        chasers = self.enc.pursuers()
        if not chasers:
            return "If you run, nobody comes after you."
        names = sorted({called(t.template.key, t.template.aspect) for t in chasers})
        who = ", ".join(names[:2]) + (" and others" if len(names) > 2 else "")
        return f"If you run, you will be {'hunted' if chasers[0].template.nature == STALKER else 'followed'} by: {who}."

    def _reachable(self, o: dict) -> tuple:
        live = self.groups                               # the rules number the living groups, nearest first
        return tuple(live[k].index for k in o["attack_groups"] if k < len(live))

    def tame_chance(self) -> int:
        """Percent chance of the member whose turn it is with the most willing beast in the fight."""
        i = self.current
        return max((rpg.taming_chance(self.party.members[i], m) for g in self.groups for m in g.members), default=0) if i is not None else 0

    # ------------------------------------------------------------- orders ----
    def choose(self, verb: str, spell: str = "", item: str = "") -> list[str]:
        """Give the current member an order. Returns what there is to tell: a refusal, or the round."""
        i = self.current
        if i is None:
            return []
        if verb not in self.verbs():
            return [f"{self.party.members[i].name} cannot {LABELS.get(verb, verb).lower()} now."]
        o = self.options()
        everyone = tuple(g.index for g in self.groups)
        if verb in (PARRY, HIDE):
            self.habits[i] = (verb, "", 1, None)
        if verb == PARRY:
            return self._accept("Parry", rpg.Defend())
        if verb == RUN:
            return self._accept("Run", rpg.Flee())
        if verb == HIDE:
            return self._accept("Hide", rpg.Hide())
        if verb in (FIGHT, BERSERK):
            return self._ask(Pending(verb, LABELS[verb], "group", groups=self._reachable(o)))
        if verb == TAME:
            return self._ask(Pending(verb, LABELS[verb], "group", groups=tuple(self.groups[k].index for k in o["tame"])))
        if verb in (BREATHE, DISPEL):
            return self._ask(Pending(verb, LABELS[verb], "group", groups=everyone))
        if verb == SPELL:
            known = next((s for s in o["spells"] if s["key"] == spell), None)
            if known is None:
                return ["Pick a spell for battle in the Spellbook tab first."]
            sp = rpg.SPELL_BY_KEY[spell]
            afford = self.party.members[i].spell_points(sp.realm) // max(1, sp.cost)
            top = min(known["max_power"], afford)
            if top < 1:
                return [f"Not enough {sp.realm} points for {sp.name}."]
            return self._ask(Pending(SPELL, sp.name, "power", spell=sp, max_power=top, groups=everyone))
        if verb == USE:
            if item not in o["items"]:
                if len(set(o["items"])) != 1:
                    return ["Pick a pill, talisman, bomb or wand in the Inventory tab first."]
                item = o["items"][0]                      # only one thing to use: no need to pick it
            it = rpg.ITEM_BY_KEY[item]
            return self._ask(Pending(USE, f"Use {it.name}", "", item=it, groups=everyone, aim=it.use_target or "self"))
        if verb == SWITCH:
            key = item if item in o["equip"] else o["equip"][0]     # the rules list the best spare weapon first
            return self._accept(f"Ready {rpg.ITEM_BY_KEY[key].name}", rpg.Equip(key))
        return []

    def _ask(self, p: Pending) -> list[str]:
        """Work out what is still open for this order and ask for it, or accept it."""
        if p.ask == "power":
            if p.max_power > 1:
                self.pending = p
                return []
            p.ask = ""
        if p.ask == "":
            target = p.aim or (p.spell.target if p.spell is not None else "group")
            p.ask = "group" if target in _AT_GROUP else "ally" if target == "ally" else "none"
        if p.ask == "group":
            if len(p.groups) > 1:
                self.pending = p
                return []
            return self._finish(p, p.groups[0] if p.groups else None)
        if p.ask == "ally":
            self.pending = p
            return []
        return self._finish(p, None)

    def power(self, n: int) -> list[str]:
        p = self.pending
        if p is None or p.ask != "power" or not 1 <= n <= p.max_power:
            return []
        self.pending = None
        p.power, p.ask = n, ""
        return self._ask(p)

    def target(self, group: int) -> list[str]:
        p = self.pending
        if p is None or p.ask != "group" or group not in p.groups or self.group(group) is None:
            return []
        self.pending = None
        return self._finish(p, group)

    def ally(self, member: int) -> list[str]:
        p = self.pending
        if p is None or p.ask != "ally" or not 0 <= member < len(self.party.members):
            return []
        self.pending = None
        return self._finish(p, self.party.members[member])

    def _finish(self, p: Pending, target) -> list[str]:
        label = p.label
        if p.verb != USE:                                 # nobody drinks a potion a round without being told
            aim = target if target is None or isinstance(target, int) else self.party.members.index(target)
            self.habits[self.current] = (p.verb, p.spell.key if p.spell is not None else "", p.power, aim)
        if isinstance(target, int):
            g = self.group(target)
            label += f" at {g.given or called(g.species, g.aspect)}"
            target = g.members[0]                         # an actor names its group even after others have fallen
        elif target is not None:
            label += f" on {target.name}"
        if p.verb == SPELL:
            order = rpg.Cast(p.spell, p.power, target)
            if p.max_power > 1:
                label += f" ({p.power})"
        elif p.verb == USE:
            order = rpg.UseItem(p.item, target)
        elif p.verb == BREATHE:
            order = rpg.Breathe(target)
        elif p.verb == DISPEL:
            order = rpg.Dispel(target)
        elif p.verb == TAME:
            order = rpg.Tame(target)
        else:
            order = rpg.Attack(target, berserk=p.verb == BERSERK)
        return self._accept(label, order)

    def back(self) -> None:
        """Drop the open choice, or take back the last order given."""
        if self.pending is not None:
            self.pending = None
        elif self.orders:
            self.orders.pop(max(self.orders))

    def repeat(self) -> list[str]:
        """Everyone who has no order yet does what they did last, or fights. Healers look for who needs it most."""
        texts, self.pending = [], None
        for _ in range(len(self.party.members) - len(self.orders)):
            i = self.current
            verb, spell, power, aim = self.habits.get(i, (FIGHT, "", 1, None))
            known = {s["key"]: s["max_power"] for s in self.options()["spells"]} if verb == SPELL else {}
            hurt = [(m.hp / m.max_hp, k) for k, m in enumerate(self.party.members) if m.alive and m.hp < m.max_hp]
            if verb == SPELL:
                sp = rpg.SPELL_BY_KEY[spell]
                if spell not in known or self.party.members[i].spell_points(sp.realm) < sp.cost or sp.kind == "heal" and not hurt:
                    verb = FIGHT                          # out of points, or nobody to heal
                elif sp.kind == "heal" and aim is not None:
                    aim = min(hurt)[1]
            if verb not in self.verbs():
                verb = FIGHT if FIGHT in self.verbs() else PARRY
            texts = self.choose(verb, spell)
            while self.pending is not None:
                p = self.pending
                if p.ask == "power":
                    texts = self.power(min(power, p.max_power))
                elif p.ask == "group":
                    texts = self.target(aim if aim in p.groups and self.group(aim) is not None else p.groups[0])
                else:
                    texts = self.ally(aim if aim is not None else i)
            if not self.orders:                           # the round has been played
                break
        return texts

    def run_all(self) -> list[str]:
        """Everyone who has no order yet runs. Those who cannot run parry."""
        texts, self.pending = [], None
        for _ in range(len(self.party.members) - len(self.orders)):
            texts = self.choose(RUN if RUN in self.verbs() else PARRY)
            if not self.orders:                           # the round has been played
                break
        return texts

    def _accept(self, label: str, order) -> list[str]:
        self.orders[self.current] = (label, order)
        if self.current is not None:
            return []
        return self.play()

    def play(self) -> list[str]:
        """Play the round with the orders given so far; members without one act on their own."""
        texts: list[str] = []
        for _ in range(50):
            orders, self.orders, self.pending = self.orders, {}, None
            events = self.enc.round({self.party.members[i]: order for i, (_label, order) in orders.items()})
            texts += [e.text for e in events if e.text and e.kind != "skill"]
            if self.state != ONGOING or self.current is not None:
                break
            texts.append("Nobody in the party can act.")
        return texts

    def spoils(self) -> list[str]:
        """What a won fight brought in, one line each: experience, gold, and who picked up what."""
        r = self.enc.result
        if self.state != WON or r is None:
            return []
        lines = [f"{r.xp_each} experience each" + (f", {r.gold} gold" if getattr(r, "gold", 0) else "") + "."]
        lines += [f"Tamed: {b.name}, {b.age} {b.kind.name}, level {b.level}" for b in r.tamed]
        for it, n, who in getattr(r, "loot", []):
            lines.append(f"{who.name if who is not None else 'No room for'}: {it.name}" + (f" x{n}" if n > 1 else ""))
        return lines

    def opening(self) -> list[str]:
        """What happened before the first round, such as who slipped into the shadows."""
        return [e.text for e in self.enc.opening if e.text]

    def fallen(self) -> list:
        """The monsters that did not survive, without those that were called up during the fight."""
        return [m for g in self.enc.monsters.groups for m in g if self._gone(m) and not m.summoned]

    def _gone(self, foe) -> bool:
        """Dead, or tamed: it is no longer out there."""
        return not foe.alive or any(foe is t for _, t in self.enc.tamed)

    def survivors(self) -> list[tuple]:
        """(placed creature, how badly it is hurt from 0 to 1, whether it goes after the party) of those that live."""
        return [(self.sources[m.uid], 1 - m.hp / m.max_hp, self.state == FLED and self.enc.would_follow(m))
                for g in self.enc.monsters.groups for m in g if not self._gone(m) and m.uid in self.sources]

    def slain(self) -> list:
        """The placed creatures that did not survive or now follow the party."""
        return [self.sources[m.uid] for g in self.enc.monsters.groups for m in g if self._gone(m) and m.uid in self.sources]
