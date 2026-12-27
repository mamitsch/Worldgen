"""A party in a dungeon: moving, searching, traps, chests, fountains, fights.

``Delve`` holds everything that changes: where the party stands, what it has
seen and found, which monsters are slain and which chests are empty. The
dungeon itself never changes. A user interface calls the methods and shows the
``Note`` objects they return; it rolls nothing itself.

    delve = Delve(world.dungeon(site_id), party, clock=clock)
    notes = delve.move(1, 0)                 # one step east
    if delve.fight:                          # an Encounter of worldgen.rpg: play it out, then
        notes = delve.after_fight()
    delve.actions()                          # what can be done here: "search", "drink", "open chest" ...
    delve.do("search")

Finding things uses the skills of Wizardry: Scouting notices floor traps and secret
doors (a thief's Skulduggery notices the traps as well), Skulduggery inspects and
disarms traps and picks locks, the strongest arm forces a lock, Climbing saves from a
pit. ``odds`` tells the chances of every member. The spells of Wizardry help a party
without a thief: Knock-Knock, Divine Trap, Detect Secret and Levitate (``cast``).
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field, replace

from ..core import py_rng
from ..play.clock import MINUTES_PER_DAY
from ..play.gather import NODE_DAYS, NODE_KINDS, nodes, work_node
from ..play import light as _light
from ..play.rest import camp as _camp
from ..data.aspects import aspect_of
from ..data.behavior import STALKER
from ..rpg import rules as R
from ..rpg.beasts import heroes
from ..rpg.combat import Encounter
from ..rpg.loot import Loot, hand_out, handed_text, stack_name, treasure_chest
from ..rpg.monsters import SIZE_MIGHT, SIZES, MonsterTemplate, varied
from ..rpg.lineage import ANCESTOR, ANCESTOR_TIER, BLINDNESS
from ..rpg.magic import cast_outside_combat, use_item_outside_combat
from ..rpg.rules import Dice, clamp
from ..rpg.legends import FINDER_BONUS, FINDER_FLOOR
from ..rpg.skills import SKILL_BY_KEY
from ..rpg.spells import spell as get_spell
from ..words import a, count, plural as _plural
from .gen import (BOSS, BOSS_EVERY, BOSS_LEVELS_ABOVE, CHEST_TRAPS, DOOR, FLOOR, FLOOR_TRAPS, FOUNTAINS, HORDE, LOCKED, PASSABLE, SECRET, STANDARD,
                  UNIQUE, WALL, Chest, Dungeon, Floor, Pack, Trap)
from .themes import QUEEN, TITAN, WARLORD
from .trials import SPIRIT_LEVELS_ABOVE, SPIRITS

STEP_MINUTES, SEARCH_MINUTES, LOCK_MINUTES = 1, 10, 5
HUNT_LEAD, HUNT_LOST = 6, 40       # steps between the party and the hunters it has just got away from, and at which they lose it
HUNT_PACE = 0.06                   # steps more per step of the party for every point of speed above it
SEARCH_RADIUS = 2
SEARCH_BONUS = 20                 # looking on purpose is easier than noticing in passing
WANDER_CHANCE = 0.012             # per step
WANDER_UNLIT = 0.6                # ... times this without a light
LIGHT = 4                         # tiles along a passage that dark vision sees; for lights see ``play.light``
FULL_PARTY = 6                    # encounters are sized for this many; smaller parties meet fewer monsters, see ``pack_scale``
BOSS_HP, TITAN_HP = 1.5, 2.5      # times the hit points of a unique monster
TITAN_ACTIONS = (0, 8)            # a titan acts twice a round, and a third time from the later level
TITAN_AIM = 1.5                   # percent per level that its blows hit more often: armour alone does not stop it
TITAN_RESOLVE, LEADER_RESOLVE = 60, 25      # percent per round to throw off sleep, paralysis and fear
REFILL_HOURS = 1                  # so many hours per danger tier of the land after its monsters were slain a room has new ones
BOSS_RETURN_DAYS = 7              # a boss is back after this many days per danger tier of its land, for those who have not beaten it
CONTENTS = 3                      # raise it when a seed fills its floors differently, see ``Delve._restock``
POISON_STEPS = 40                 # poison of traps and fountains wears off after this many steps or rounds
POISON_BITE = 5                   # ... and costs a hit point every so many steps, but never the last one
APTITUDE_PRIMARY, APTITUDE_CLASS = 25, 12    # percent: the skill is a main skill of the class / open to the class
SKILL_OF = {"notice trap": ("scouting", "skulduggery"), "find secret": ("scouting",), "inspect chest": ("skulduggery",),
            "disarm chest": ("skulduggery",), "disarm trap": ("skulduggery",), "pick lock": ("skulduggery",),
            "pick door": ("skulduggery",)}
FUMBLE_MARGIN = 40                # a disarming that fails by more than this sets the trap off
SPELLS_BELOW = ("knock_knock", "divine_trap", "detect_secret", "levitate")
LEVITATE_STEPS = 30               # per power level: the party floats over pits
DIRECTIONS = {"n": (0, -1), "s": (0, 1), "e": (1, 0), "w": (-1, 0)}


@dataclass
class Note:
    """Something that happened. ``kind`` is for the program, ``text`` for the player."""
    kind: str
    text: str
    data: dict = field(default_factory=dict)


@dataclass
class _FloorState:
    seen: set = field(default_factory=set)
    secrets: set = field(default_factory=set)        # secret doors found
    unlocked: set = field(default_factory=set)       # doors
    known_traps: set = field(default_factory=set)
    spent_traps: set = field(default_factory=set)    # sprung or disarmed
    cleared: set = field(default_factory=set)        # room ids whose monsters are slain
    opened: set = field(default_factory=set)         # chest ids
    safe_chests: set = field(default_factory=set)    # trap gone
    open_locks: set = field(default_factory=set)     # chest ids
    inspected: dict = field(default_factory=dict)    # chest id -> what the party believes
    sips: dict = field(default_factory=dict)         # fountain id -> sips taken
    tasted: set = field(default_factory=set)         # fountain ids whose effect is known
    divined: set = field(default_factory=set)        # chest ids whose trap a spell has named: ``inspected`` is certain
    passed: set = field(default_factory=set)         # secret doors already walked past (one passive check each)
    warned: set = field(default_factory=set)         # rooms at whose door the party has stopped for a warning
    worked: dict = field(default_factory=dict)       # node id -> minute at which it was gathered
    slain_at: dict = field(default_factory=dict)     # room id -> minute of the clock at which its monsters died

    def to_dict(self) -> dict:
        out = {}
        for k, v in self.__dict__.items():
            out[k] = {str(a): b for a, b in v.items()} if isinstance(v, dict) else sorted(list(t) if isinstance(t, tuple) else t for t in v)
        return out

    @staticmethod
    def from_dict(d: dict) -> "_FloorState":
        s = _FloorState()
        for k, v in d.items():
            if isinstance(getattr(s, k), dict):
                setattr(s, k, {int(a): b for a, b in v.items()})
            else:
                setattr(s, k, {tuple(t) if isinstance(t, list) else t for t in v})
        return s


def stair_way(floor, at: tuple[int, int]) -> tuple[int, int]:
    """The step with which one walks onto a stair: from the open floor in front of it towards the wall behind it. A
    stair up rises that way, a stair down sinks that way. In a niche there is only one; elsewhere north goes first."""
    x, y = at
    is_wall = lambda dx, dy: floor.tile(x + dx, y + dy) in "#S "
    def fit(way):
        dx, dy = way
        return 4 * (not is_wall(-dx, -dy)) + 2 * is_wall(dx, dy) + (is_wall(dy, dx) and is_wall(-dy, -dx))
    return max(((0, -1), (1, 0), (0, 1), (-1, 0)), key=fit)


def party_level(party) -> float | None:
    """Average level of the living members."""
    alive = [m for m in (party.members if hasattr(party, "members") else party or []) if m.alive]
    return sum(m.level for m in alive) / len(alive) if alive else None


def monster_template(species_key: str, level: int, solo: bool = False, name: str | None = None,
                     boss: bool = False, variant: str = "", gifts: tuple = (), might: float = 1.0) -> MonsterTemplate:
    """Combat values of a dungeon monster: a species of the fauna at the level the floor asks for.
    ``solo`` makes it as tough as a creature that always fights alone; ``variant`` and ``gifts`` see ``gen.make_boss``."""
    from ..data import fauna
    base = MonsterTemplate.from_creature(fauna.BY_KEY[species_key], level=level)
    if not solo:
        return base
    t = MonsterTemplate.derive(base.key, level, base.kinds, base.size, name or base.name, (1, 1),
                               deathless=True)
    if might != 1.0:
        t = _scaled(t, might, might)
    if not boss:
        return t
    more = TITAN_HP if variant == TITAN else BOSS_HP
    t = replace(_scaled(t, more, 1.0), xp=t.xp * 3, rally=tuple(gifts))
    if variant:
        t = _levelled(t)
    if variant == TITAN:
        return replace(t, actions=1 + sum(level >= x for x in TITAN_ACTIONS), resolve=TITAN_RESOLVE,
                       attacks=tuple(replace(a, to_hit=a.to_hit + round(TITAN_AIM * level)) for a in t.attacks))
    if variant:                             # it strikes over the heads of its followers
        return replace(t, attacks=tuple(replace(a, reach=R.LONG) for a in t.attacks),
                       resolve=LEADER_RESOLVE)
    return t


def _levelled(t: MonsterTemplate) -> MonsterTemplate:
    """A dragon or a colossus gains far more from being a boss than a goblin does: with this, half of what sets
    them apart in size and hide is taken back, so that a theme decides the look of a boss, not whether it can be beaten."""
    even = SIZE_MIGHT[SIZES.index(t.size)] ** -0.5
    return replace(_scaled(t, even, even), ac=t.ac + round((10 - t.level * 0.55 - t.ac) / 2))


def _scaled(t: MonsterTemplate, hp: float, damage: float) -> MonsterTemplate:
    """The same monster with more or fewer hit points and harder or softer blows."""
    def times(d: Dice, f: float) -> Dice:
        return Dice(d.n, d.sides, max(0, d.bonus + round(d.mean * (f - 1))))
    return replace(t, hp=times(t.hp, hp), attacks=tuple(replace(a, damage=times(a.damage, damage)) for a in t.attacks))


def pack_scale(living: int, members: int | None = None) -> float:
    """What part of a full pack comes for a party. The heads fall more slowly than the party does (three meet
    seven tenths, not half), so that each of a small party earns more: experience is shared among the living.
    Two exceptions keep it survivable: a lone hero meets a sixth, and the fallen of a party make its packs smaller in step."""
    living = clamp(living, 1, FULL_PARTY)
    members = clamp(members or living, living, FULL_PARTY)
    full = (members / FULL_PARTY) ** 0.5 if members > 1 else 1 / FULL_PARTY
    return full * living / members


def spawn_pack(pack: Pack, rng, party_size: int = FULL_PARTY, share: float = 1.0, members: int | None = None,
               aspect_key: tuple | None = None) -> list:
    """The monsters of an encounter as groups for ``Encounter``, the nearest first. A boss with followers
    stands behind them. ``party_size`` counts the living, ``members`` all of the party. With an ``aspect_key``
    (seed, name) the pack may have an aspect (``data.aspects``), always the same for the same key; a boss has none."""
    scale = share * pack_scale(party_size, members)
    groups = []
    names = ([pack.name] if pack.kind in (UNIQUE, BOSS) else []) + list(pack.lieutenants)
    for i, (key, level, count) in enumerate(pack.groups):
        if i < len(names):
            tpl = monster_template(key, level, True, names[i].split(",")[0], pack.kind == BOSS and i == 0,
                                   pack.variant, pack.gifts, pack.might)
            n = 1
        else:
            tpl = monster_template(key, level)
            if aspect_key is not None:
                tpl = varied(tpl, aspect_of(*aspect_key, key, level))
            n = max(3 if pack.kind == HORDE else 1, round(count * scale))
        groups.append(tpl.spawn_group(rng, n))
    return groups[1:] + groups[:1] if pack.variant else groups


def _entourage(pack: Pack) -> str:
    if pack.variant == TITAN:
        return " It needs no guards."
    if pack.variant == WARLORD:
        return " " + " and ".join(n.split(",")[0] for n in pack.lieutenants) + (
            " stand at its side." if len(pack.lieutenants) > 1 else " and its guards stand before it.")
    return " The floor before it crawls with its brood." if pack.variant == QUEEN else ""


class _Prowlers:
    """Stands in for the world when the party sleeps: what may find it are the wanderers of the floor."""

    def __init__(self, floor: Floor):
        self.keys = sorted({g[0] for p in floor.wandering for g in p.groups})

    def fauna(self, x, y, level=None) -> dict:
        return {"land": [(k, 1.0 / len(self.keys)) for k in self.keys]}


class Delve:
    def __init__(self, dungeon: Dungeon, party, clock=None, seed=0, rng: random.Random | None = None):
        self.dungeon = dungeon
        self.party = party
        self.clock = clock
        self.rng = rng or py_rng("delve", dungeon.seed, seed)
        self.depth = 1
        self.pos = dungeon.floor(1).up
        self.prev = self.pos
        self.state = {f.depth: _FloorState() for f in dungeon.floors}
        self.fight: Encounter | None = None
        self.fight_pack: Pack | None = None
        self.over: str | None = None          # "left" or "defeat"
        self.passages: dict[str, int] = {}    # party -> depth of the last boss it has beaten, see ``enter``
        self.closed = 0                       # the floors down to this one stay behind on this visit
        self.steps = 0
        self.floating = 0                     # steps left of a Levitate spell
        self.embers: list = []                # what the light had to say since the last note of it, see ``glow``
        self._nodes: dict = {}
        self.trial: list = []                 # (member, insight) at stake in the fight with a spirit
        self.fight_depth: int | None = None   # floor the monsters of the fight come from, if not this one
        self.hunt: dict | None = None         # hunters on the trail of the party, see ``_hunted``
        self._look()

    # ------------------------------------------------------------- gathering
    @property
    def nodes(self) -> dict:
        """What can be gathered on this floor right now: place -> ``play.gather.Node``."""
        if self.depth not in self._nodes:
            self._nodes[self.depth] = nodes(self.dungeon.seed, self.depth, self.floor)
        now, worked = self.clock.minutes if self.clock is not None else 0, self.here.worked
        return {at: n for at, n in self._nodes[self.depth].items()
                if n.id not in worked or now - worked[n.id] >= NODE_DAYS * MINUTES_PER_DAY}

    def harvest(self) -> list[Note]:
        b = self._blocked()
        if b:
            return b
        node = self.nodes.get(self.pos)
        if node is None:
            return [Note("nothing", "There is nothing to gather here.")]
        take, done = work_node(self.alive, node, self.rng)
        if done:
            self.here.worked[node.id] = int(self.clock.minutes) if self.clock is not None else 0
            self._tick(take.minutes)
        return [Note("gather", take.text, {"items": [(it.key, n, m.name if m is not None else None) for it, n, m in take.items]})]

    # ------------------------------------------------------------------ read
    @property
    def floor(self) -> Floor:
        return self.dungeon.floor(self.depth)

    @property
    def here(self) -> _FloorState:
        return self.state[self.depth]

    @property
    def members(self) -> list:
        return list(self.party.members if hasattr(self.party, "members") else self.party)

    @property
    def alive(self) -> list:
        return [m for m in self.members if m.alive]

    def passable(self, x: int, y: int) -> bool:
        t = self.floor.tile(x, y)
        return t in PASSABLE or (t == SECRET and (x, y) in self.here.secrets) or (t == LOCKED and (x, y) in self.here.unlocked)

    def tile_shown(self, x: int, y: int) -> str:
        """What the party knows of a tile: ' ' unseen, otherwise the tile; an unfound secret door is wall."""
        if (x, y) not in self.here.seen:
            return " "
        t = self.floor.tile(x, y)
        if t == SECRET:
            return SECRET if (x, y) in self.here.secrets else WALL
        if t == LOCKED and (x, y) in self.here.unlocked:
            return DOOR
        return t

    def view(self) -> dict:
        """Everything a screen needs: the known map and what is on it."""
        f, st = self.floor, self.here
        feats = []
        for (x, y), c in f.chests.items():
            if (x, y) in st.seen:
                feats.append({"kind": "chest", "x": x, "y": y, "open": c.id in st.opened})
        for (x, y), fo in f.fountains.items():
            if (x, y) in st.seen:
                feats.append({"kind": "fountain", "x": x, "y": y, "dry": st.sips.get(fo.id, 0) >= fo.sips,
                              "effect": fo.kind if fo.id in st.tasted else None})
        for (x, y) in st.known_traps - st.spent_traps:
            if (x, y) not in f.traps:
                continue
            feats.append({"kind": "trap", "x": x, "y": y, "name": FLOOR_TRAPS[f.traps[(x, y)].kind][0]})
        for (x, y), n in self.nodes.items():
            if (x, y) in st.seen:
                feats.append({"kind": "node", "x": x, "y": y, "what": n.kind, "name": NODE_KINDS[n.kind][1]})
        up = "stair_up" if self.depth - 1 > self.closed or self.depth == 1 else None
        for at, kind in ((f.up, up), (f.down, "stair_down"), (self.portal, "portal")):
            if kind is None:
                continue
            if at and at in st.seen:
                feats.append({"kind": kind, "x": at[0], "y": at[1]})
                if kind != "portal":
                    feats[-1]["way"] = stair_way(f, at)
                if kind == "stair_down":
                    feats[-1]["sign"] = self._sign_below()
        return {"dungeon": self.dungeon.name, "depth": self.depth, "floors": self.dungeon.depth, "tier": f.tier,
                "position": self.pos, "size": f.size,
                "map": ["".join(self.tile_shown(x, y) for x in range(f.size)) for y in range(f.size)],
                "features": feats, "actions": self.actions(), "spells": self.spells(), "stair_sign": self.stair_sign(), "floating": self.floating, "in_fight": self.fight is not None,
                "reach": self.reach, "smothered": self.smothered, "boss_slain": f.boss is not None and f.boss in st.cleared, "closed": self.closed}

    # --------------------------------------------------------------- portals
    @property
    def _who(self) -> str:
        """Whose passage counts: a party with a ``key`` of its own has its own way through the dungeon."""
        return getattr(self.party, "key", None) or "party"

    @property
    def beaten(self) -> int:
        """Depth of the last boss this party has slain here, 0 for none."""
        return self.passages.get(self._who, 0)

    @property
    def portal(self) -> tuple[int, int] | None:
        """Where on this floor the portal of a slain boss stands: beside the stair behind its hall, and on
        the last floor in the hall itself, beside the hoard."""
        if self.beaten < 1:
            return None
        if self.depth == self.beaten == self.dungeon.depth:
            return self.floor.gate
        return self.floor.gate if self.depth <= self.beaten + 1 and self.depth % BOSS_EVERY == 1 and self.depth > 1 else None

    def leave(self) -> list[Note]:
        """Step through the portal, out into the open."""
        b = self._blocked()
        if b:
            return b
        if self.pos != self.portal:
            return [Note("nothing", "There is no portal here.")]
        self._tick(STEP_MINUTES)
        self.over = "left"
        return [Note("exit", f"The portal lets the party out of {self.dungeon.name}. It stays open.",
                     {"entrance": self.dungeon.entrance, "portal": True})]

    def stair_sign(self) -> dict | None:
        """The sign of the stair down the party stands on; None anywhere else. See ``_sign_below``."""
        return self._sign_below() if self.pos == self.floor.down else None

    def _sign_below(self) -> dict | None:
        """What waits below the stair down of this floor, or None on the last floor: depth, recommended
        level, whether the party is ``ready`` for it, whether a boss still blocks the stair, and a text."""
        f = self.floor
        if f.down is None:
            return None
        below, level = self.depth + 1, party_level(self.party)
        need = self.dungeon.recommended(below)
        boss = self.dungeon.floor(below).boss is not None and self.dungeon.floor(below).boss not in self.state[below].cleared
        return {"depth": below, "recommended_level": need, "party_level": level, "ready": level is None or level >= need,
                "boss": boss, "guarded": f.boss is not None and f.boss not in self.here.cleared, "position": f.down,
                "text": f"Floor {below}{', home of a boss' if boss else ''}: recommended from level {self.dungeon.recommended_text(below)}."
                + (" Magic light is smothered down there." if self.dungeon.smothers(below) else "")}

    def text(self) -> list[str]:
        v = self.view()
        g = [list(r) for r in v["map"]]
        glyph = {"chest": "C", "fountain": "F", "trap": "^", "stair_up": "<", "stair_down": ">", "portal": "O", "node": "*"}
        for ft in v["features"]:
            g[ft["y"]][ft["x"]] = glyph[ft["kind"]]
        g[self.pos[1]][self.pos[0]] = "@"
        return ["".join(r) for r in g]

    def actions(self) -> list[str]:
        if self.fight or self.over:
            return []
        f, st, out = self.floor, self.here, ["search", "camp"]
        c = f.chests.get(self.pos)
        if c and c.id not in st.opened:
            out += ["inspect chest", "open chest"]
            if c.id not in st.safe_chests:          # offered for every chest: only inspecting tells a trap apart
                out.append("disarm chest")
            if c.locked and c.id not in st.open_locks:
                out += ["pick lock", "force lock"]
        fo = f.fountains.get(self.pos)
        if fo and st.sips.get(fo.id, 0) < fo.sips:
            out.append("drink")
        if self.pos in self.nodes:
            out.append("harvest")
        if self._known_near():
            out.append("disarm trap")
        if self._near(lambda p: f.tile(*p) == LOCKED and p not in st.unlocked):
            out += ["pick door", "force door"]
        if self._seekers():
            out.append("meditate")
        if self.pos == self.portal:
            out.append("portal")
        if self.pos == f.up and (self.depth == 1 or self.depth - 1 > self.closed):
            out.append("ascend")
        if self.pos == f.down:
            out.append("descend")
        return out

    def do(self, action: str, who=None) -> list[Note]:
        """Run an action by its name from ``actions()``."""
        table = {"search": self.search, "camp": self.camp, "inspect chest": self.inspect_chest,
                 "open chest": self.open_chest, "disarm chest": self.disarm_chest, "pick lock": self.pick_lock,
                 "force lock": self.force_lock, "drink": self.drink, "disarm trap": self.disarm_trap,
                 "pick door": self.pick_door, "force door": self.force_door, "ascend": self.ascend,
                 "descend": self.descend, "portal": self.leave, "meditate": self.meditate, "harvest": self.harvest}
        if action in DIRECTIONS:
            return self.move(*DIRECTIONS[action])
        if action in ("drink", "inspect chest", "disarm chest", "pick lock", "force lock", "disarm trap",
                      "pick door", "force door") and who is not None:
            return table[action](who)
        return table[action]()

    # ---------------------------------------------------------------- helpers
    def _near(self, test, radius: int = 1) -> list:
        x, y = self.pos
        return [(x + dx, y + dy) for dy in range(-radius, radius + 1) for dx in range(-radius, radius + 1)
                if (dx or dy) and test((x + dx, y + dy))]

    # ---------------------------------------------------------------- hunted
    def _hunted(self, fight: Encounter, pack: Pack) -> list[Note]:
        """Hunters do not wait in their room when the party has got away: they come after it."""
        left = [[m.hp / m.max_hp for m in g if m.alive and not m.fled and not m.summoned and m.template.nature == STALKER]
                if not fight.foes_stay else [] for g in fight.monsters.groups]
        mine = [m.attr("spd") for m in self.alive if m.can_act] or [1]
        theirs = [m.attr("spd") for g in fight.monsters.groups for m in g if m.alive and not m.fled and m.template.nature == STALKER]
        if not any(left):
            return []
        pace = clamp(1 + HUNT_PACE * (sum(theirs) / len(theirs) - sum(mine) / len(mine)), 0.6, 1.6)
        self.hunt = {"pack": pack.id, "depth": self.fight_depth or self.depth, "lead": float(HUNT_LEAD), "pace": pace, "left": left}
        return [Note("hunted", "They are hunters, and they are on your trail. Standing still or camping lets them catch up.",
                     {"pack": pack.id})]

    def _catch_up(self, camping: bool = False) -> list[Note]:
        """The fight with the hunters, once they have reached the party."""
        h = self.hunt
        if h is None:
            return []
        if h["lead"] > HUNT_LOST:
            self.hunt = None
            return [Note("hunted", "The hunters have lost your trail.", {})]
        if h["lead"] > 0 and not camping:
            return []
        f = self.dungeon.floor(h["depth"])
        pack = next(p for p in list(f.packs.values()) + f.wandering if p.id == h["pack"])
        self.prev = self.pos                                # there is nowhere to fall back to
        return [Note("hunted", "The hunters find the camp!" if camping else "The hunters have caught up!", {})] + self._start_fight(pack, hunt=h)

    def _tick(self, minutes: int) -> None:
        if self.hunt is not None:
            self.hunt["lead"] -= minutes / STEP_MINUTES * self.hunt["pace"]
        if self.clock is not None:
            self.clock.advance(minutes)
        self.embers += _light.burn(self.party, minutes, self.smothered)

    def glow(self) -> list[Note]:
        """What the light had to say since it was last asked."""
        said, self.embers = self.embers, []
        return [Note("light", t) for t in said]

    def _air(self) -> list[Note]:
        return [Note("smothered", "Something on this floor smothers magic light. Only the flame of a torch burns bright here.")] if self.smothered else []

    @property
    def smothered(self) -> bool:
        """Does this floor smother magic light?"""
        return self.dungeon.smothers(self.depth)

    def _wear_off(self) -> None:
        """A step counts like a round for spells, sleep and poison."""
        self.floating = max(0, self.floating - 1)
        for m in self.alive:
            if m.has(R.POISONED) and self.steps % POISON_BITE == 0 and m.hp > 1:
                m.hp -= 1
            m.tick_conditions()

    def _chance(self, m, task: str, rating: int, bonus: int = 0) -> tuple[int, str]:
        """(percent, skill used). A point of skill is a percent; the class counts, then dexterity (or
        intelligence for Scouting) and level. ``rating`` is the difficulty of a trap or lock, about 35 to 100."""
        best = (-999, SKILL_OF[task][0])
        for skill in SKILL_OF[task]:
            learns = m.cls.may_learn(skill)
            if not learns and skill != SKILL_OF[task][0]:
                continue
            apt = APTITUDE_PRIMARY if skill in m.cls.primary else APTITUDE_CLASS if learns else 0
            v = apt + m.skill(skill) + m.attr(SKILL_BY_KEY[skill].attribute) + 2 * m.level
            best = max(best, (v + FINDER_BONUS * (m.legend(skill) > 0), skill))
        floor = FINDER_FLOOR if m.legend(best[1]) > 1 else 2
        return clamp(round(best[0] + bonus - 0.7 * (rating - 35)), floor, 98), best[1]

    def _roll(self, m, task: str, rating: int, bonus: int = 0) -> int:
        """Margin of an attempt: 0 or more is a success, from which the skill used may improve."""
        chance, skill = self._chance(m, task, rating, bonus)
        margin = chance - self.rng.randint(1, 100)
        if margin >= 0:
            m.use_skill(skill, self.rng, lessons=m.rules.lessons_exploring)
        return margin

    def _ablest(self, task: str):
        able = heroes([m for m in self.alive if m.can_act] or self.alive)
        return max(able, key=lambda m: self._chance(m, task, 35)[0], default=None)

    def odds(self, action: str) -> list[dict]:
        """Chance of every living member at an action from ``actions()``, best first: for the screen that
        asks who should try. Empty for actions without a skill. It never tells whether a chest is trapped."""
        rating = self._rating(action)
        if rating is None:
            return []
        if action in ("force lock", "force door"):
            rows = [(m.name, self._force_chance(m), "strength") for m in self.alive]
        else:
            bonus = SEARCH_BONUS if action == "inspect chest" else 0
            rows = [(m.name, *self._chance(m, action, rating, bonus)) for m in heroes(self.alive)]
        return [{"who": n, "chance": c, "skill": k} for n, c, k in sorted(rows, key=lambda r: -r[1])]

    def _rating(self, action: str) -> int | None:
        c = self._chest()
        if action in ("inspect chest", "disarm chest", "pick lock", "force lock"):
            return c.difficulty if c else None
        if action in ("pick door", "force door"):
            return self._door_rating() if self._door() else None
        if action == "disarm trap":
            near = self._known_near()
            return self.floor.traps[near[0]].difficulty if near else None
        return None

    def _door_rating(self) -> int:
        return 38 + 4 * self.floor.tier

    def _force_chance(self, m) -> int:
        return clamp(4 * m.attr("str") - 3 * self.floor.tier - 15, 5, 85)

    def _known_near(self) -> list:
        return self._near(lambda p: p in self.here.known_traps and p not in self.here.spent_traps)

    def _save(self, m, what: str | None, tier: int, difficulty: int) -> bool:
        if what is None:
            return False
        if what == "climbing":
            return m.skill_check("climbing", self.rng, difficulty)
        return self.rng.randint(1, 100) <= clamp(25 + 3 * m.attr(what) + m.level - 3 * tier, 5, 90)

    def _look(self) -> None:
        """Mark what the party sees from where it stands: the whole room it is in, or the tiles around and as far
        along the passages as its light reaches. Doors, open ones too, hide what is behind them."""
        f, st = self.floor, self.here
        x, y = self.pos
        room = f.room_of(x, y)
        light = self.reach
        if room and light > _light.GLIMMER:
            for ty in range(room.y - 1, room.y + room.h + 1):
                for tx in range(room.x - 1, room.x + room.w + 1):
                    st.seen.add((tx, ty))
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                st.seen.add((x + dx, y + dy))
        for dx, dy in DIRECTIONS.values():
            for k in range(1, light + 1):
                tx, ty = x + dx * k, y + dy * k
                st.seen.update(((tx, ty), (tx + dy, ty + dx), (tx - dy, ty - dx)))
                if f.tile(tx, ty) != FLOOR:
                    break

    def look(self) -> None:
        """See again from the same spot, when the light has changed."""
        self._look()

    @property
    def reach(self) -> int:
        """Tiles the party sees along a passage: by its light, or because somebody who sees in total darkness leads the way."""
        own = _light.reach(self.party, self.smothered)
        return max(own, LIGHT) if any(not BLINDNESS[m.sight][2] for m in self.alive) else own

    @property
    def _wander_chance(self) -> float:
        """Whoever carries no light is found less often."""
        return WANDER_CHANCE if getattr(self.party, "lit", True) else WANDER_CHANCE * WANDER_UNLIT

    def _blocked(self) -> list[Note] | None:
        if self.over:
            return [Note("over", "The delve is over.")]
        if self.fight is not None and self.fight.winner is None:
            return [Note("fight", "There is a fight to finish first.")]
        if self.fight is not None:
            return self.after_fight()
        if not self.alive:
            self.over = "defeat"
            return [Note("defeat", "Nobody is left standing.")]
        return None

    # ----------------------------------------------------------------- moving
    def move(self, dx: int, dy: int) -> list[Note]:
        """One step. Stops at walls, locked doors and at a trap somebody has just noticed."""
        b = self._blocked()
        if b:
            return b
        f, st = self.floor, self.here
        to = (self.pos[0] + dx, self.pos[1] + dy)
        t = f.tile(*to)
        if t == LOCKED and to not in st.unlocked:
            st.seen.add(to)
            return [Note("locked", "The door is locked.", {"at": to})]
        if not self.passable(*to):
            return [Note("wall", "A wall.")]
        if self.depth <= self.closed and not f.rooms[f.boss].inside(*to):
            return [Note("sealed", "The way back has closed behind the party. Only the portal leads out.", {"at": to})]
        notes: list[Note] = []
        trap = f.traps.get(to)
        armed = trap is not None and to not in st.spent_traps
        if armed and to not in st.known_traps:
            scout = self._ablest("notice trap")
            if scout and self._roll(scout, "notice trap", trap.difficulty) >= 0:
                st.known_traps.add(to)
                return [Note("trap_found", f"{scout.name} stops the party: {a(FLOOR_TRAPS[trap.kind][0])} ahead.",
                             {"at": to, "trap": trap.kind, "who": scout.name})]
        warning = self._boss_door(to)
        if warning:
            return [warning]
        self.prev, self.pos = self.pos, to
        self.steps += 1
        self._tick(STEP_MINUTES)
        if self.hunt is not None:
            self.hunt["lead"] += 1
        self._wear_off()
        self._look()
        notes += self.glow()
        if armed and trap.kind == "pit" and self.floating > 0:
            st.known_traps.add(to)
            notes.append(Note("floated", "The party floats over a pit.", {"at": to}))
        elif armed:
            notes += self._spring(trap.kind, FLOOR_TRAPS, trap.difficulty, at=to)
            if self.fight or self.over:
                return notes
        notes += self._notice_secrets()
        if self.pos != to:                          # a teleporter took the party elsewhere
            return notes + self._enter_room()
        notes += self._enter_room() or self._catch_up()
        if self.fight:
            return notes
        if to in f.fountains:
            notes.append(Note("fountain", "A fountain bubbles here.", {"at": to}))
        if to in self.nodes:
            notes.append(Note("node", f"The party finds {NODE_KINDS[self.nodes[to].kind][1]}.", {"at": to}))
        if to in f.chests and f.chests[to].id not in st.opened:
            notes.append(Note("chest", "A chest stands here.", {"at": to}))
        if to == f.down:
            sign = self.stair_sign()
            notes.append(Note("stairs", f"Stairs lead down into the dark. {sign['text']}", sign))
        elif to == f.up:
            notes.append(Note("stairs", "Stairs lead up." if self.depth > 1 else "The stairs lead back to daylight."))
        if not f.room_of(*to) and self.rng.random() < self._wander_chance:
            notes += self._wanderers(0.6)
        return notes

    def _boss_door(self, to: tuple[int, int]) -> Note | None:
        """The party stops once before it enters the hall of a living boss, and learns what level it takes."""
        f, st = self.floor, self.here
        hall = f.rooms[f.boss] if f.boss is not None else None
        if hall is None or not hall.inside(*to) or hall.inside(*self.pos) or hall.id in st.cleared | st.warned:
            return None
        st.warned.add(hall.id)
        level, need = party_level(self.party), self.dungeon.recommended(self.depth)
        ready = level is None or level >= need
        return Note("boss_door", f"The hall of a boss lies ahead: recommended from level {self.dungeon.recommended_text(self.depth)}. "
                    + ("One more step wakes it." if ready else f"The party is only level {int(level)}. One more step wakes it."),
                    {"at": to, "recommended_level": need, "party_level": level, "ready": ready})

    def _enter_room(self) -> list[Note]:
        f, st = self.floor, self.here
        room = f.room_at(*self.pos)
        if room is None or room.id in st.cleared or room.id not in f.packs:
            return []
        h = self.hunt
        ours = h is not None and h["depth"] == self.depth and h["pack"] == f.packs[room.id].id
        return self._start_fight(f.packs[room.id], hunt=h if ours else None)      # its hunters are out, and near

    def _start_fight(self, pack: Pack, share: float = 1.0, hunt: dict | None = None) -> list[Note]:
        """``hunt``: the pack comes after the party, it does not wait in its room."""
        groups = spawn_pack(pack, self.rng, len(self.alive), share, len(self.members),
                            (self.dungeon.seed, f"{self.depth}:{pack.room}:{pack.id}"))
        self.fight_depth = None
        if hunt is not None:                                # those who are left, with their wounds
            self.fight_depth = hunt["depth"]
            for g, left in zip(groups, hunt["left"]):
                del g[len(left):]
                for m, share_left in zip(g, left):
                    m.hp = max(1, round(m.max_hp * share_left))
            groups = [g for g in groups if g]
            self.hunt = None
        self.fight = Encounter(self.party, groups, rng=random.Random(self.rng.getrandbits(48)),
                               dark=2 * (pack.kind != BOSS),    # a boss's hall is lit
                               faint=_light.faint(self.party, self.smothered))
        self.fight.foes_stay = pack.kind == BOSS                # a boss does not leave its hall
        self.fight_pack = pack
        count = sum(len(g) for g in groups)
        if pack.kind == BOSS:
            text = f"{pack.name} rises to defend its hall!" + _entourage(pack)
        elif pack.kind == UNIQUE:
            text = f"{pack.name} bars the way!"
        elif pack.kind == HORDE:
            text = f"A horde: {count} {_plural(groups[0][0].template.name.lower())} swarm from the dark!"
        else:
            text = f"Monsters! {count} x {groups[0][0].template.name}."
        return [Note("encounter", text, {"kind": pack.kind, "pack": pack.id, "room": pack.room, "count": count,
                                         "level": pack.level, "variant": pack.variant, "gifts": pack.gifts})]

    def _wanderers(self, share: float) -> list[Note]:
        packs = self.floor.wandering
        return self._start_fight(self.rng.choice(packs), share) if packs else []

    def after_fight(self) -> list[Note]:
        """Call when the fight is decided. Slain monsters stay slain; after a flight the party is back
        where it came from and the monsters wait."""
        fight, pack = self.fight, self.fight_pack
        if fight is None:
            return []
        if fight.winner is None:
            return [Note("fight", "The fight is not over.")]
        self.fight = self.fight_pack = None
        trial, self.trial = self.trial, []
        if trial and fight.winner == "party":
            return [Note("victory", "The spirit bows and fades.", {"pack": pack.id, "kind": pack.kind})] \
                + [self._insight(m, t, s) for m, t, s in trial if m.alive]
        if fight.winner == "party":
            notes = [Note("victory", "The way is clear.", {"pack": pack.id, "kind": pack.kind})]
            if pack.room >= 0:
                home = self.state[self.fight_depth or self.depth]
                home.cleared.add(pack.room)
                if self.clock is not None:
                    home.slain_at[pack.room] = self.clock.minutes
            if pack.kind == BOSS:
                last = self.depth == self.dungeon.depth
                new = self.depth > self.beaten
                self.passages[self._who] = max(self.beaten, self.depth)
                notes.append(Note("boss_slain", f"{pack.name.split(',')[0]} is dead. "
                                  + ("Its hoard is yours." if last else "The stair down lies open."),
                                  {"depth": self.depth, "last": last}))
                if new:
                    notes.append(Note("portal", ("A portal opens in the hall and leads out." if last else
                                                 "Beside the foot of the stair a portal opens and leads out.")
                                      + " Whoever leaves comes back in there, and the floors above are closed for good.",
                                      {"depth": self.depth if last else self.depth + 1}))
                skills = sorted({SKILL_BY_KEY[s].name for held in self.dungeon.trials.values() for s in held}) if last else []
                if skills:
                    notes.append(Note("trial", f"The hall is full of old mastery. Here legends are made in {', '.join(skills)}."))
                if last and self.has_ancestor and any(m.seeks_ancestor for m in self.alive):
                    notes.append(Note("trial", "Something as old as the blood of your party watches in this hall. Meditate, and it will answer."))
            return notes
        if fight.winner == "monsters" or not self.alive:
            self.over = "defeat"
            return [Note("defeat", "The party has fallen in the dark.")]
        self.pos = self.prev
        return [Note("fled", "The party runs back the way it came.", {"position": self.pos})] + self._hunted(fight, pack)

    # ---------------------------------------------------------------- trials
    def _seekers(self) -> list:
        """(member, tier, skill) of everybody whom this hall can raise above Grandmaster, see ``trials``."""
        f = self.floor
        if self.depth != self.dungeon.depth or f.boss is None \
                or (f.boss not in self.here.cleared and self.beaten < self.depth):
            return []
        room = f.room_at(*self.pos)
        if room is None or room.id != f.boss:
            return []
        return [(m, t, s) for m in self.alive if m.can_act for s in m.skills
                if (t := m.trial_open(s)) and s in self.dungeon.trials.get(t.key, ())] \
            + [(m, None, ANCESTOR) for m in self.alive if m.can_act and m.seeks_ancestor and self.has_ancestor]

    @property
    def has_ancestor(self) -> bool:
        """Is the hall of the last boss old enough for the trial of the ancestor? Those of the Divine trials always are."""
        return self.dungeon.floors[-1].tier >= ANCESTOR_TIER or "divine" in self.dungeon.trials

    def _insight(self, m, tier, skill: str) -> Note:
        if tier is None:
            m.insights.add(ANCESTOR)
            return Note("insight", f"{m.name} has stood before the ancestor: the blood can become ancestral.", {"who": m.name})
        m.insights.add(f"{tier.key}:{skill}")
        return Note("insight", f"{m.name} sees what lies beyond mastery: {SKILL_BY_KEY[skill].name} can become {tier.name}.",
                    {"who": m.name, "skill": skill, "tier": tier.key})

    def meditate(self) -> list[Note]:
        """Seek insight in the hall of the last boss. Legends and those who seek their ancestor must face its spirit."""
        found = self._seekers()
        if not found:
            return [Note("nothing", "The hall is silent.")]
        self._tick(60)
        calm = [x for x in found if x[1] is not None and x[1].key == "legendary"]
        if calm:
            return [self._insight(*x) for x in calm]
        self.trial = found
        boss = self.floor.packs[self.floor.boss]
        top, key = max(m.level for m, _, _ in found), boss.groups[0][0]
        level = max(self.floor.tier + BOSS_LEVELS_ABOVE, SPIRIT_LEVELS_ABOVE + top)
        name = boss.name.split(",")[0]
        echoes, might = SPIRITS[self.dungeon.theme]
        notes = self._start_fight(Pack(-1, -1, BOSS, [(key, level, 1), (key, top, echoes)], f"Spirit of {name}", TITAN,
                                       might=might))
        return [Note("trial", f"The spirit of {name} answers.")] + notes

    # -------------------------------------------------------------- searching
    def _notice_secrets(self) -> list[Note]:
        """Walking past a secret door: one chance to notice it."""
        f, st, notes = self.floor, self.here, []
        for p in self._near(lambda p: f.tile(*p) == SECRET and p not in st.secrets and p not in st.passed):
            st.passed.add(p)
            scout = self._ablest("find secret")
            if scout and self._roll(scout, "find secret", 45 + 4 * f.tier) >= 0:
                st.secrets.add(p)
                st.seen.add(p)
                notes.append(Note("secret_found", f"{scout.name} notices a draught: a secret door!", {"at": p}))
        return notes

    def search(self) -> list[Note]:
        """Search the walls and the floor around the party (ten minutes)."""
        b = self._blocked()
        if b:
            return b
        f, st, notes = self.floor, self.here, []
        self._tick(SEARCH_MINUTES)
        scout, eyes = self._ablest("find secret"), self._ablest("notice trap")
        for p in self._near(lambda p: f.tile(*p) == SECRET and p not in st.secrets, SEARCH_RADIUS):
            if self._roll(scout, "find secret", 35 + 4 * f.tier, SEARCH_BONUS) >= 0:
                st.secrets.add(p)
                st.seen.add(p)
                notes.append(Note("secret_found", f"{scout.name} finds a secret door!", {"at": p}))
        for p in self._near(lambda p: p in f.traps and p not in st.known_traps and p not in st.spent_traps, SEARCH_RADIUS):
            if self._roll(eyes, "notice trap", f.traps[p].difficulty, SEARCH_BONUS) >= 0:
                st.known_traps.add(p)
                st.seen.add(p)
                notes.append(Note("trap_found", f"{eyes.name} spots {a(FLOOR_TRAPS[f.traps[p].kind][0])}.",
                                  {"at": p, "trap": f.traps[p].kind}))
        if self.rng.random() < self._wander_chance * SEARCH_MINUTES / 2:
            return notes + self._wanderers(0.6)
        return notes or [Note("nothing", "The search turns up nothing.")]

    # ------------------------------------------------------------------ traps
    def _spring(self, kind: str, table: dict, difficulty: int, at=None, opener=None) -> list[Note]:
        name, who, sides, cond, save = table[kind]
        f, tier = self.floor, self.floor.tier
        if at is not None:
            self.here.spent_traps.add(at)
            self.here.known_traps.add(at)
        notes = [Note("trap", f"{a(name).capitalize()}!", {"trap": kind, "at": at})]
        alive = self.alive
        targets = {"one": [self.rng.choice(alive)] if alive else [], "front": alive[:3], "all": alive,
                   "opener": [opener or (alive[0] if alive else None)], "none": []}[who]
        for m in [t for t in targets if t is not None and t.alive]:
            saved = self._save(m, save, tier, difficulty)
            if sides:
                dmg = sum(self.rng.randint(1, sides) for _ in range(1 + tier // 3))
                dmg = min(dmg // 2 if saved else dmg, max(1, m.max_hp // 2))     # no trap fells a healthy adventurer at once
                dmg = m.take_damage(dmg)
                if dmg:
                    notes.append(Note("damage", f"{m.name} takes {dmg} damage" + (" and dies." if not m.alive else "."),
                                      {"who": m.name, "amount": dmg, "dead": not m.alive}))
            if cond and not saved and m.alive:
                turns = POISON_STEPS if cond == R.POISONED else self.rng.randint(3, 6)
                if m.add_condition(cond, turns):
                    notes.append(Note("condition", f"{m.name} is {cond}.", {"who": m.name, "condition": cond}))
        if kind == "drain":
            for m in alive:
                for pool in getattr(m, "sp", {}).values():
                    pool[0] //= 2
            notes.append(Note("drain", "A cold light pulls the magic out of the party."))
        elif kind == "teleporter":
            rooms = [r for r in f.rooms if r.kind in ("room", "entry")]
            room = self.rng.choice(rooms)
            self.prev = self.pos = room.center
            self._look()
            notes.append(Note("teleport", "The world lurches. The party stands somewhere else.", {"position": self.pos}))
        elif kind == "alarm":
            notes.append(Note("alarm", "The noise rolls through the halls."))
            notes += self._wanderers(1.0)
        if not self.alive:
            self.over = "defeat"
            notes.append(Note("defeat", "Nobody is left standing."))
        return notes

    def disarm_trap(self, who=None) -> list[Note]:
        b = self._blocked()
        if b:
            return b
        f, st = self.floor, self.here
        near = self._known_near()
        if not near:
            return [Note("nothing", "There is no trap in reach.")]
        at = near[0]
        trap: Trap = f.traps[at]
        who = who or self._ablest("disarm trap")
        self._tick(LOCK_MINUTES)
        margin = self._roll(who, "disarm trap", trap.difficulty)
        if margin >= 0:
            st.spent_traps.add(at)
            return [Note("disarmed", f"{who.name} disarms the {FLOOR_TRAPS[trap.kind][0]}.", {"at": at, "who": who.name})]
        if margin < -FUMBLE_MARGIN:
            return [Note("fumble", f"{who.name} slips!")] + self._spring(trap.kind, FLOOR_TRAPS, trap.difficulty, at=at)
        return [Note("failed", f"{who.name} cannot work out the mechanism.", {"at": at})]

    # ------------------------------------------------------------------ doors
    def _door(self):
        near = self._near(lambda p: self.floor.tile(*p) == LOCKED and p not in self.here.unlocked)
        return near[0] if near else None

    def pick_door(self, who=None) -> list[Note]:
        b = self._blocked()
        if b:
            return b
        at = self._door()
        if at is None:
            return [Note("nothing", "There is no locked door in reach.")]
        who = who or self._ablest("pick door")
        self._tick(LOCK_MINUTES)
        if self._roll(who, "pick door", self._door_rating()) >= 0:
            self.here.unlocked.add(at)
            return [Note("unlocked", f"{who.name} picks the lock.", {"at": at, "who": who.name})]
        return [Note("failed", f"{who.name} cannot open the lock.", {"at": at})]

    def force_door(self, who=None) -> list[Note]:
        b = self._blocked()
        if b:
            return b
        at = self._door()
        if at is None:
            return [Note("nothing", "There is no locked door in reach.")]
        who = who or max(self.alive, key=lambda m: m.attr("str"))
        self._tick(STEP_MINUTES)
        who.spend_stamina(4)
        if self.rng.randint(1, 100) <= self._force_chance(who):
            self.here.unlocked.add(at)
            notes = [Note("unlocked", f"{who.name} breaks the door open.", {"at": at, "who": who.name})]
        else:
            notes = [Note("failed", f"{who.name} throws a shoulder against the door. It holds.", {"at": at})]
        if self.rng.random() < 0.15:                 # the noise carries
            notes += self._wanderers(0.6)
        return notes

    # ----------------------------------------------------------------- chests
    def _chest(self) -> Chest | None:
        c = self.floor.chests.get(self.pos)
        return c if c and c.id not in self.here.opened else None

    def inspect_chest(self, who=None) -> list[Note]:
        """Look for a trap. As in Wizardry the answer is only as good as the one who looks."""
        b = self._blocked()
        if b:
            return b
        c = self._chest()
        if c is None:
            return [Note("nothing", "There is no closed chest here.")]
        who = who or self._ablest("inspect chest")
        self._tick(STEP_MINUTES)
        armed = c.trap if c.id not in self.here.safe_chests else None
        if c.id in self.here.divined or self._roll(who, "inspect chest", c.difficulty, SEARCH_BONUS) >= 0:
            guess = armed
        else:
            guess = self.rng.choice([None] + [k for k in CHEST_TRAPS if k != armed])
        self.here.inspected[c.id] = guess
        text = f"{who.name} thinks: " + (f"{a(CHEST_TRAPS[guess][0])}." if guess else "no trap.")
        return [Note("inspected", text + (" The chest is locked." if c.locked and c.id not in self.here.open_locks else ""),
                     {"guess": guess, "who": who.name, "locked": c.locked and c.id not in self.here.open_locks})]

    def disarm_chest(self, who=None) -> list[Note]:
        b = self._blocked()
        if b:
            return b
        c = self._chest()
        if c is None:
            return [Note("nothing", "There is no closed chest here.")]
        who = who or self._ablest("disarm chest")
        self._tick(LOCK_MINUTES)
        if c.id in self.here.safe_chests:
            return [Note("nothing", f"{who.name} finds nothing to disarm.")]
        margin = self._roll(who, "disarm chest", c.difficulty)
        if not c.trap:
            if margin >= 0:
                self.here.safe_chests.add(c.id)
                return [Note("nothing", f"{who.name} is sure: there is no trap.")]
            return [Note("failed", f"{who.name} cannot disarm it.")]
        if margin >= 0:
            self.here.safe_chests.add(c.id)
            return [Note("disarmed", f"{who.name} disarms the {CHEST_TRAPS[c.trap][0]}.", {"who": who.name})]
        if margin < -FUMBLE_MARGIN:
            return [Note("fumble", f"{who.name} sets it off!")] + self._chest_trap(c, who)
        return [Note("failed", f"{who.name} cannot disarm it.")]

    def _chest_trap(self, c: Chest, who) -> list[Note]:
        self.here.safe_chests.add(c.id)
        return self._spring(c.trap, CHEST_TRAPS, c.difficulty, opener=who)

    def pick_lock(self, who=None) -> list[Note]:
        b = self._blocked()
        if b:
            return b
        c = self._chest()
        if c is None or not c.locked or c.id in self.here.open_locks:
            return [Note("nothing", "There is no lock to pick here.")]
        who = who or self._ablest("pick lock")
        self._tick(LOCK_MINUTES)
        if self._roll(who, "pick lock", c.difficulty) >= 0:
            self.here.open_locks.add(c.id)
            return [Note("unlocked", f"{who.name} picks the lock of the chest.", {"who": who.name})]
        return [Note("failed", f"{who.name} cannot open the lock.")]

    def force_lock(self, who=None) -> list[Note]:
        """Break the chest open. It works more often than picking, but a trap inside goes off."""
        b = self._blocked()
        if b:
            return b
        c = self._chest()
        if c is None or not c.locked or c.id in self.here.open_locks:
            return [Note("nothing", "There is no lock to force here.")]
        who = who or max(self.alive, key=lambda m: m.attr("str"))
        self._tick(STEP_MINUTES)
        who.spend_stamina(4)
        if self.rng.randint(1, 100) > self._force_chance(who):
            return [Note("failed", f"{who.name} hammers at the lock. It holds.")]
        self.here.open_locks.add(c.id)
        notes = [Note("unlocked", f"{who.name} breaks the lock.", {"who": who.name})]
        if c.trap and c.id not in self.here.safe_chests:
            notes += self._chest_trap(c, who)
        return notes

    def open_chest(self, who=None) -> list[Note]:
        b = self._blocked()
        if b:
            return b
        c = self._chest()
        if c is None:
            return [Note("nothing", "There is no closed chest here.")]
        if c.locked and c.id not in self.here.open_locks:
            return [Note("locked", "The chest is locked.")]
        who = who or self._ablest("disarm chest")
        notes: list[Note] = []
        if c.trap and c.id not in self.here.safe_chests:
            notes += self._chest_trap(c, who)
            if self.fight or self.over or self.pos != (c.x, c.y):
                return notes                         # alarm, death or teleporter: the chest stays shut
        self.here.opened.add(c.id)
        loot: Loot = treasure_chest(c.level, self.rng, c.rich)
        alive = heroes(self.alive)
        for i, m in enumerate(alive):
            m.gold += loot.gold // len(alive) + (i < loot.gold % len(alive))
        got = [(it, part, m) for it, n in loot.items for m, part in hand_out(alive, it, n)]
        notes.append(Note("loot", f"In the chest: {loot.describe()}.",
                          {"gold": loot.gold, "items": [(it.key, n, m.name if m is not None else None) for it, n, m in got]}))
        for it, n, m in got:
            notes.append(Note("item", handed_text(it, [(m, n)]), {"item": it.key, "count": n, "who": m.name if m is not None else None}))
        return notes

    # ----------------------------------------------------------------- magic
    def spells(self) -> list[dict]:
        """Who can cast which spell of use down here right now, for a menu."""
        if self.fight or self.over:
            return []
        return [{"who": m.name, "spell": s.key, "name": s.name, "power": m.max_power(s), "cost": s.cost,
                 "useful": self._spell_helps(s.key)}
                for m in self.alive if m.can_act for s in m.castable() if s.key in SPELLS_BELOW and m.max_power(s) > 0]

    def _spell_helps(self, key: str) -> bool:
        c = self._chest()
        if key == "knock_knock":
            return bool(self._door() or (c and c.locked and c.id not in self.here.open_locks))
        if key == "divine_trap":
            return bool(c and c.id not in self.here.safe_chests and c.id not in self.here.divined)
        return key == "detect_secret" or self.floating == 0

    def cast(self, who, spell: str, power: int = 1, target=None) -> list[Note]:
        """Cast a spell while exploring: the four of ``SPELLS_BELOW`` act on the dungeon, healing and the
        like on the party. Raises ``ValueError`` when the caster cannot."""
        b = self._blocked()
        if b:
            return b
        self._tick(STEP_MINUTES)
        return self._magic(cast_outside_combat(who, get_spell(spell), power, target, self.party, self.rng), who)

    def use_item(self, who, item, target=None) -> list[Note]:
        """Use a potion, scroll or wand while exploring; one that holds a spell of ``SPELLS_BELOW`` works too."""
        b = self._blocked()
        if b:
            return b
        self._tick(STEP_MINUTES)
        return self._magic(use_item_outside_combat(who, item, target, self.party, self.rng), who)

    def _magic(self, events, who) -> list[Note]:
        notes = []
        for e in events:
            if e.kind == "utility" and e.detail in SPELLS_BELOW:
                notes += getattr(self, "_" + e.detail)(who, e.amount)
            elif e.text:
                notes.append(Note("magic", e.text, {"event": e.kind}))
        return notes

    def _knock_knock(self, who, power: int) -> list[Note]:
        c, door = self._chest(), self._door()
        chest = c is not None and c.locked and c.id not in self.here.open_locks
        if not chest and door is None:
            return [Note("nothing", "There is no lock in reach.")]
        rating = c.difficulty if chest else self._door_rating()
        if self.rng.randint(1, 100) > clamp(round(50 + 15 * power + who.level - 0.7 * (rating - 35)), 5, 98):
            return [Note("failed", "The lock rattles, but holds.")]
        if chest:
            self.here.open_locks.add(c.id)
            return [Note("unlocked", "The lock of the chest springs open.", {"who": who.name})]
        self.here.unlocked.add(door)
        return [Note("unlocked", "The door springs open.", {"at": door, "who": who.name})]

    def _divine_trap(self, who, power: int) -> list[Note]:
        c = self._chest()
        if c is None:
            return [Note("nothing", "There is no closed chest here.")]
        if self.rng.randint(1, 100) > clamp(round(60 + 12 * power + who.level - 0.7 * (c.difficulty - 35)), 5, 98):
            return [Note("failed", "The vision stays clouded.")]        # unlike a thief a spell never names a wrong trap
        trap = c.trap if c.id not in self.here.safe_chests else None
        self.here.divined.add(c.id)
        self.here.inspected[c.id] = trap
        return [Note("inspected", f"The spell shows {a(CHEST_TRAPS[trap][0])}." if trap else "The spell shows no trap.",
                     {"guess": trap, "who": who.name, "certain": True,
                      "locked": c.locked and c.id not in self.here.open_locks})]

    def _detect_secret(self, who, power: int) -> list[Note]:
        """Shows every secret door and trap within reach; no roll."""
        f, st, notes = self.floor, self.here, []
        for p in self._near(lambda p: f.tile(*p) == SECRET and p not in st.secrets, 3 + 2 * power):
            st.secrets.add(p)
            st.seen.add(p)
            notes.append(Note("secret_found", f"{who.name} senses a secret door.", {"at": p}))
        for p in self._near(lambda p: p in f.traps and p not in st.known_traps and p not in st.spent_traps, 3 + 2 * power):
            st.known_traps.add(p)
            st.seen.add(p)
            notes.append(Note("trap_found", f"{who.name} senses {a(FLOOR_TRAPS[f.traps[p].kind][0])}.",
                              {"at": p, "trap": f.traps[p].kind}))
        return notes or [Note("nothing", "Nothing is hidden near by.")]

    def _levitate(self, who, power: int) -> list[Note]:
        self.floating = max(self.floating, LEVITATE_STEPS * power)
        return [Note("floating", "The party rises a hand's breadth off the floor.", {"steps": self.floating})]

    # -------------------------------------------------------------- fountains
    def drink(self, who=None) -> list[Note]:
        """One sip for one member, or with ``who=None`` for everybody while the fountain lasts."""
        b = self._blocked()
        if b:
            return b
        fo = self.floor.fountains.get(self.pos)
        st = self.here
        if fo is None:
            return [Note("nothing", "There is no fountain here.")]
        notes = []
        thirsty = [who] if who is not None else self.alive
        if fo.id in st.tasted and fo.kind in ("healing", "mana") and st.sips.get(fo.id, 0) < fo.sips:
            # the water is known: no sip is wasted on those who lack nothing
            thirsty = [m for m in thirsty if (m.hp < m.max_hp if fo.kind == "healing" else any(now < top for now, top in m.sp.values()))]
            if not thirsty:
                name = who.name if who is not None else "nobody"
                return [Note("nothing", f"This water closes wounds, but {name} {'is not' if who is not None else 'is'} hurt." if fo.kind == "healing" else
                             f"This water restores spell points, but {name} {'does not need' if who is not None else 'needs'} any.")]
        for m in thirsty:
            if st.sips.get(fo.id, 0) >= fo.sips:
                notes.append(Note("dry", "The fountain has run dry."))
                break
            st.sips[fo.id] = st.sips.get(fo.id, 0) + 1
            tier = self.floor.tier
            if fo.kind == "healing":
                n = m.heal(m.max_hp)
                text = f"{m.name} drinks and regains {count(n, 'hit point')}." if n else f"{m.name} drinks. It is good for wounds, but {m.name} has none."
            elif fo.kind == "mana":
                n = m.restore_spell_points(10 ** 6)
                text = f"{m.name} drinks and regains {count(n, 'spell point')}." if n else f"{m.name} drinks. It clears the mind, but {m.name} lacks no spell points."
            elif fo.kind == "vigor":
                m.restore_stamina(m.max_stamina)
                for c in (R.WEAKENED, R.SLOWED, R.AFRAID, R.NAUSEATED):
                    m.cure(c)
                text = f"{m.name} drinks and feels fresh."
            elif fo.kind == "purity":
                cured = [c for c in (R.POISONED, R.DISEASED, R.PARALYZED, R.BLINDED) if m.cure(c)]
                text = f"{m.name} drinks" + (f" and is no longer {', '.join(cured)}." if cured else ". Clean water.")
            elif fo.kind == "poison":
                dmg = m.take_damage(min(max(0, m.hp - 1), self.rng.randint(1, 3 + tier)))     # foul water never kills outright
                m.add_condition(R.POISONED, POISON_STEPS)
                text = f"{m.name} drinks, retches and takes {dmg} damage."
            else:
                m.add_condition(R.ASLEEP, self.rng.randint(3, 6))
                m.restore_stamina(m.max_stamina // 2)
                text = f"{m.name} drinks and sinks to the floor, fast asleep."
            notes.append(Note("drink", text, {"who": m.name, "fountain": fo.kind}))
            if fo.id not in st.tasted:
                st.tasted.add(fo.id)
                notes.append(Note("fountain_known", FOUNTAINS[fo.kind][0], {"fountain": fo.kind}))
                if fo.kind in ("poison", "stupor") and who is None:
                    break                             # the others have seen enough
        return notes

    # ----------------------------------------------------------------- stairs
    def descend(self) -> list[Note]:
        b = self._blocked()
        if b:
            return b
        f = self.floor
        if self.pos != f.down:
            return [Note("nothing", "There are no stairs down here.")]
        if f.boss is not None and f.boss not in self.here.cleared:
            return [Note("guarded", "The boss still guards the stair.")]
        self.depth += 1
        self.prev = self.pos = self.floor.up
        self._tick(STEP_MINUTES)
        self._look()
        return [Note("descend", f"Floor {self.depth} of {self.dungeon.depth}. The air grows colder.",
                     {"depth": self.depth, "tier": self.floor.tier})] + self._air() + self._refill()

    def ascend(self) -> list[Note]:
        b = self._blocked()
        if b:
            return b
        if self.pos != self.floor.up:
            return [Note("nothing", "There are no stairs up here.")]
        if self.depth > 1 and self.depth - 1 <= self.closed:
            return [Note("sealed", "The stair up has closed. Only the portal leads out.")]
        self._tick(STEP_MINUTES)
        if self.depth == 1:
            self.over = "left"
            return [Note("exit", f"The party climbs out of {self.dungeon.name}.", {"entrance": self.dungeon.entrance})]
        self.depth -= 1
        self.prev = self.pos = self.floor.down
        self._look()
        return [Note("ascend", f"Back up to floor {self.depth}.", {"depth": self.depth})] + self._air() + self._refill()

    def enter(self, depth: int | None = None) -> list[Note]:
        """Come into the dungeon, or back into it. Behind every third floor waits a boss: a party that has beaten
        one starts at the portal behind it, and the floors above are closed to it. Whoever left without beating
        the next boss, on foot or after a defeat, starts at the top of its three floors, where cleared rooms stay empty
        for a while (``_refill``). What was found and opened stays so.

        ``depth`` puts the party on the first stair of a floor instead and leaves the monsters as they are."""
        self.over = self.hunt = None
        self.closed = 0 if depth else self.beaten
        done = self.closed == self.dungeon.depth
        self.depth = depth or min(self.closed + 1, self.dungeon.depth)
        self.prev = self.pos = self.portal if self.closed else self.floor.up
        self._look()
        text = f"The party enters {self.dungeon.name}."
        if done:
            text = f"The portal takes the party to the last hall of {self.dungeon.name}. Nothing is left to fight here."
        elif self.closed:
            text = f"The portal takes the party to floor {self.depth} of {self.dungeon.name}."
        for d in range(self.closed + 1, min(self.closed + BOSS_EVERY, self.dungeon.depth) + 1):
            self.state[d].warned.clear()
        return [Note("enter", text, {"depth": self.depth, "portal": self.closed > 0})] \
            + self._air() + self._refill()

    def _boss_returns(self, depth: int) -> None:
        """A boss others have slain is back after ``BOSS_RETURN_DAYS`` for every danger tier of the land, and its
        hoard with it. The party that has beaten it never meets it again."""
        f, st = self.dungeon.floor(depth), self.state[depth]
        if self.clock is None or f.boss is None or f.boss not in st.cleared or self.beaten >= depth:
            return
        since = st.slain_at.setdefault(f.boss, self.clock.minutes)
        if self.clock.minutes - since < BOSS_RETURN_DAYS * self.dungeon.danger * MINUTES_PER_DAY:
            return
        st.cleared.discard(f.boss)
        del st.slain_at[f.boss]
        hall = f.rooms[f.boss]
        for c in (c.id for at, c in f.chests.items() if hall.inside(*at)):
            for known in (st.opened, st.safe_chests, st.open_locks, st.divined):
                known.discard(c)
            st.inspected.pop(c, None)

    def _refill(self) -> list[Note]:
        """On arrival at a floor: rooms whose monsters died ``REFILL_HOURS`` per danger tier ago have new
        ones. A floor does not fill while the party stays on it. Chests stay empty. For bosses see
        ``_boss_returns``. Without a clock nothing changes."""
        if self.clock is None:
            return []
        self._boss_returns(self.depth)
        f, st, now = self.floor, self.here, self.clock.minutes
        here = f.room_of(*self.pos)
        back = []
        for room in sorted(st.cleared):
            since = st.slain_at.setdefault(room, now)     # an old save does not know when: count from today
            if room != f.boss and room in f.packs and (here is None or room != here.id) and now - since >= REFILL_HOURS * self.dungeon.danger * 60:
                back.append(room)
        for room in back:
            st.cleared.discard(room)
            del st.slain_at[room]
        return [Note("refilled", "Fresh tracks: new monsters have moved in here.", {"rooms": back})] if back else []

    # ---------------------------------------------------------------- resting
    def camp(self, hours: int | None = None) -> list[Note]:
        """Sleep in the dungeon (needs a clock). A cleared room behind the party is the safest place
        there is, but the wandering monsters of the floor may still find it."""
        b = self._blocked()
        if b:
            return b
        if self.clock is None:
            return [Note("nothing", "Without a clock nobody knows how long to sleep.")]
        if self.hunt is not None and self.hunt["lead"] <= HUNT_LOST:
            return self._catch_up(camping=True)
        f = self.floor
        room = f.room_of(*self.pos)
        quiet = room is not None and (room.id in self.here.cleared or room.id not in f.packs)
        danger = max(1.0, f.tier * (0.5 if quiet else 1.0))
        result = _camp(self.party, self.clock, hours, danger=danger, rng=self.rng, place="dungeon",
                       world=_Prowlers(f), tile=(0, 0))
        notes = [Note("rest", line, {"hours": result.hours}) for line in result.log]
        if result.interrupted:
            notes += self._wanderers(0.6)
        return notes

    # ---------------------------------------------------------------- saving
    def to_dict(self) -> dict:
        return {"contents": CONTENTS, "site_id": self.dungeon.site_id, "seed": self.dungeon.seed, "depth": self.depth, "pos": list(self.pos),
                "prev": list(self.prev), "over": self.over, "steps": self.steps, "floating": self.floating,
                "passages": dict(self.passages), "closed": self.closed, "hunt": self.hunt,
                "floors": {str(d): s.to_dict() for d, s in self.state.items()}}

    def load(self, data: dict) -> "Delve":
        self.depth = data["depth"]
        self.pos, self.prev = tuple(data["pos"]), tuple(data["prev"])
        self.over, self.steps = data["over"], data["steps"]
        self.floating = data.get("floating", 0)
        self.hunt = data.get("hunt")
        self.state = {int(d): _FloorState.from_dict(s) for d, s in data["floors"].items()}
        if data.get("contents", 1) < 3:
            self._rearrange()
        if data.get("contents", 1) < 2:
            self._restock()
        self.closed = data.get("closed", 0)
        if "passages" in data:
            self.passages = {k: int(v) for k, v in data["passages"].items()}
        else:                                   # a save from before the portals: the bosses it has slain count
            self.passages = {"party": max((d for d, s in self.state.items() if self.dungeon.floor(d).boss in s.cleared), default=0)}
        self.fight = self.fight_pack = None
        self.rng = py_rng("delve", self.dungeon.seed, "loaded", self.steps)
        return self

    def _rearrange(self) -> None:
        """The save is from before things had their places: the same stairs, chests, fountains and traps stood
        elsewhere in the same rooms. The party knows them where they are now."""
        for depth, st in self.state.items():
            f = self.dungeon.floor(depth)
            st.known_traps = {f.moved.get(t, t) for t in st.known_traps} & set(f.traps)
            st.spent_traps = {f.moved.get(t, t) for t in st.spent_traps} & set(f.traps)
            for old, new in f.moved.items():
                if old in st.seen and new in (f.up, f.down):
                    st.seen |= {(new[0] + dx, new[1] + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)}
                elif old in st.seen and (new in f.chests or new in f.fountains or new in st.known_traps):
                    st.seen.add(new)
        f = self.floor
        if self.pos in f.moved and f.moved[self.pos] in (f.up, f.down):
            self.prev = self.pos = f.moved[self.pos]

    def _restock(self) -> None:
        """The save is from a version that put other monsters, chests, fountains and traps on the same floors.
        The map stays as the party knows it, and so do its victories over bosses; the rest starts afresh."""
        for depth, old in self.state.items():
            f = self.dungeon.floor(depth)
            new = self.state[depth] = _FloorState(seen=old.seen, secrets=old.secrets, unlocked=old.unlocked, passed=old.passed)
            if f.boss is not None and f.boss in old.cleared:
                new.cleared.add(f.boss)
                hall = f.rooms[f.boss]
                new.opened |= {c.id for at, c in f.chests.items() if hall.inside(*at)}      # its hoard was theirs already
        here = self.floor.room_of(*self.pos)
        if here is not None and here.id != self.floor.boss:
            self.here.cleared.add(here.id)                  # nothing springs up around the party

    # ------------------------------------------------------------- pathing
    def path_to(self, target: tuple[int, int], through_unknown: bool = False) -> list[tuple[int, int]]:
        """Steps (dx, dy) along known passable tiles to ``target``; empty when there is no way."""
        from collections import deque
        start = self.pos
        came = {start: None}
        q = deque([start])
        while q:
            p = q.popleft()
            if p == target:
                break
            for dx, dy in DIRECTIONS.values():
                n = (p[0] + dx, p[1] + dy)
                if n in came or not self.passable(*n) or (not through_unknown and n not in self.here.seen):
                    continue
                came[n] = p
                q.append(n)
        if target not in came:
            return []
        steps, p = [], target
        while came[p] is not None:
            steps.append((p[0] - came[p][0], p[1] - came[p][1]))
            p = came[p]
        return steps[::-1]
