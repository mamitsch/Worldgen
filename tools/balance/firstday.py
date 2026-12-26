"""M7: new parties of level 1, played through the keys of the game.

    python tools/balance/firstday.py [--worlds 24] [--first 1] [--days 1] [--goal 0]

Each world gets one party of the companions the game suggests. It hunts what it can beat, runs when it is badly hurt and
goes to an inn to sleep. With ``--goal 4`` it plays on until everybody has reached that level (allow ``--days 30``),
goes to town for beds, the temple and trade, and the report tells after how many fights each level came.
Nothing is drawn, so this says nothing about the screens.
"""
from __future__ import annotations

import os
import tempfile
from collections import Counter

from common import across, parser

MAX_KEYS = 60_000            # a party that is stuck stops here


class Player:
    def __init__(self, seed: int):
        import pygame
        from gameui.app import App
        from gameui.game import Game
        from worldgen import WorldConfig, generate_world
        self.pg = pygame
        self.g = Game(generate_world(WorldConfig.preset("smaller", seed=seed)), create=True)
        self.app = App(self.g, (1280, 800))
        self.keys = 0
        self.steps = {(0, -1): pygame.K_UP, (0, 1): pygame.K_DOWN, (-1, 0): pygame.K_LEFT, (1, 0): pygame.K_RIGHT,
                      (-1, -1): pygame.K_KP7, (1, -1): pygame.K_KP9, (-1, 1): pygame.K_KP1, (1, 1): pygame.K_KP3}
        self.st: Counter = Counter()
        self.marks: dict[int, tuple] = {}
        for k in (pygame.K_F3, pygame.K_F5, pygame.K_RETURN):     # the companions, then on
            self.key(k)
        self.home, self.home_tile, self.target = (self.g.x, self.g.y), self.g.tile_xy, None

    def key(self, k) -> None:
        k = self.pg.key.key_code(k) if isinstance(k, str) else k
        self.app.handle(self.pg.event.Event(self.pg.KEYDOWN, key=k, unicode="", mod=0))
        self.keys += 1

    @property
    def P(self):
        return self.g.rpg.members

    def health(self) -> float:
        alive = [m for m in self.P if m.alive]
        return sum(m.hp for m in alive) / max(1, sum(m.max_hp for m in alive))

    # ------------------------------------------------------------ fights ----
    def battle(self) -> None:
        from gameui import combat as C
        from worldgen import rpg
        g, b, alive, keys = self.g, self.g.battle, sum(m.alive for m in self.P), self.keys
        while g.battle is not None and b.state == C.ONGOING and self.keys < keys + 3000:
            i = b.current
            if i is None:
                g.battle_events([])
                self.keys += 1
                continue
            if b.pending is not None:
                ask = b.pending.ask
                weak = min(range(len(self.P)), key=lambda k: (not self.P[k].alive, self.P[k].hp / max(1, self.P[k].max_hp)))
                self.key(self.pg.K_1 + (min(b.pending.max_power, 2) - 1 if ask == "power" else 0 if ask == "group" else weak))
                continue
            m, verbs = self.P[i], b.verbs()
            if self.health() < 0.25 and C.RUN in verbs:
                self.key("r")
                continue
            if C.SPELL in verbs:
                known = [s.key for s in g.party[i].spells]
                ready = {s["key"] for s in b.options()["spells"]}
                hurt = min(x.hp / max(1, x.max_hp) for x in self.P if x.alive)
                can = [k for k in known if k in ready and m.spell_points(rpg.SPELL_BY_KEY[k].realm) >= rpg.SPELL_BY_KEY[k].cost]
                pick = next((k for k in can if rpg.SPELL_BY_KEY[k].kind == "heal" and hurt < 0.5), None) \
                    or next((k for k in can if rpg.SPELL_BY_KEY[k].hostile), None)
                if pick:
                    g.selected_spell = known.index(pick)
                    before = len(b.orders), b.pending, b.round
                    self.key("s")
                    if (len(b.orders), b.pending, b.round) != before or g.battle is None or b.state != C.ONGOING:
                        continue
            self.key("f" if C.FIGHT in verbs else "p")
        self.st["fights"] += 1
        self.st[b.state] += 1
        self.st["deaths"] += alive - sum(m.alive for m in self.P)
        self.key(self.pg.K_RETURN)
        self.levels()

    def levels(self) -> None:
        g = self.g
        for i, m in enumerate(self.P):
            while m.alive and m.can_level_up:
                self.key(self.pg.K_1 + i)
                self.key("v")
                if g.levelup is None:
                    break
                for n in range(200):
                    skills = [s for s in g.character.skills if s.trainable]
                    if m.skill_points <= 0 or not skills:
                        break
                    g.train(skills[n % len(skills)].key)
                for _ in range(20):
                    if m.spell_picks <= 0 or not m.learnable_spells():
                        break
                    g.learn(m.learnable_spells()[0].key)
                self.key(self.pg.K_RETURN)
        low = min(m.level for m in self.P)
        for level in range(2, low + 1):
            self.marks.setdefault(level, (round((g.clock.minutes - 480) / 1440, 1), self.st["fights"]))

    # -------------------------------------------------------------- town ----
    def to_town(self) -> bool:
        """Walk to the inn of the settlement in this tile, over the world map if need be. True when its screen is open."""
        g = self.g
        town = g.town_here()
        if (town is None or not town.inn) and g.tile_xy != self.home_tile:
            self.key("m")
            g.look_world(*self.home_tile)
            self.key("t")
            for _ in range(80):
                if g.over:
                    return False
                if g.battle is not None:
                    self.battle()
                elif g.levelup is not None:
                    self.key(self.pg.K_RETURN)
                elif g.journey is None:
                    break
                else:
                    self.key("t")
            if g.mode == "world":
                self.key("m")
            town = g.town_here()
        if town is None or not town.inn or not town.inn.position:
            return False
        for _ in range(900):
            if g.over:
                return False
            if g.battle is not None:
                self.battle()
            elif g.town is not None:
                return True
            elif g.town_in_reach:
                self.key("n")
                return g.town is not None
            elif not self.step(*town.inn.position[:2]):
                self.key(".")
        return False

    def trade(self) -> None:
        """Trophies and spare gear for gold, then the dead to the temple."""
        g = self.g
        town = g.town
        general = next((s for s in town.shops if s.kind == "general"), None)
        if general is not None and g.has_trophies:
            g.town_service = general.id
            g.sell_trophies()
        keep = ("potion", "arrow", "stone", "quarrel", "shot", "knife", "supplies")
        for i, m in enumerate(self.P):
            self.key(self.pg.K_1 + i)
            for shop in town.shops:
                g.town_service, g.town_selling = shop.id, True
                for _ in range(30):
                    rows, gold = [r for r in shop.buying(m) if not any(k in r["key"] for k in keep)], g.party_gold()
                    if not rows:
                        break
                    g.trade(rows[0]["key"])
                    if g.party_gold() == gold:
                        break
        g.town_selling = False
        for i, m in enumerate(self.P):
            if not m.alive and town.temple is not None:
                g.town_service = "temple"
                g.raise_dead(i)

    def rest(self) -> None:
        g = self.g
        if not self.to_town():
            if g.battle is None and not g.over:
                self.key("r")
            return
        self.trade()
        rooms = {r["key"]: r for r in g.town.inn.listing(g.rpg)}
        g.town_service = "inn"
        g.stay("room" if "room" in rooms and g.party_gold() > 5 * rooms["room"]["price"] else
               "common" if rooms["common"]["affordable"] else "stable")
        self.key(self.pg.K_ESCAPE)

    # ----------------------------------------------------------- walking ----
    def step(self, tx: int, ty: int) -> bool:
        g = self.g
        sign = lambda v: (v > 0) - (v < 0)                  # noqa: E731
        dx, dy = sign(tx - g.x), sign(ty - g.y)
        for way in ((dx, dy), (dx, 0), (0, dy), (dy, dx), (-dy, -dx), (dx, -dy if dy else 1), (-dx if dx else 1, dy)):
            if way != (0, 0):
                at = g.x, g.y
                self.key(self.steps[way])
                if g.battle is not None or g.town is not None or (g.x, g.y) != at:
                    return True
        return False

    def prey(self):
        level = sum(m.level for m in self.P) / len(self.P)
        near = [t for t in self.g.creatures_near(110) if self.g.hostile(t[3]) and t[3].level <= level + 1]
        return (self.g.x + near[0][1], self.g.y + near[0][2]) if near else None

    def play(self, minutes: int, goal: int) -> None:
        g, hunts, lost = self.g, 0, 0
        while g.clock.minutes < 480 + minutes and self.keys < MAX_KEYS and not g.over:
            if self.app.dialog is not None:
                self.key(self.pg.K_ESCAPE)
            elif g.journey is not None:
                self.key("x")
            elif g.town is not None:
                self.key(self.pg.K_ESCAPE)
            elif g.battle is not None:
                self.battle()
            elif goal and min(m.level for m in self.P) >= goal:
                break
            elif self.health() < 0.6 or any(not m.alive for m in self.P) and self.st["vain"] < 20 \
                    and (g.party_gold() >= 40 * self.P[0].level or sum(not m.alive for m in self.P) >= 4):
                before = self.health(), sum(m.alive for m in self.P)
                self.rest()
                self.st["rests"] += 1
                if (self.health(), sum(m.alive for m in self.P)) <= before and g.battle is None:
                    self.st["vain"] += 1
                    if self.st["vain"] > 25:
                        break
            else:
                if hunts % 5 == 0 or self.target is None:
                    self.target = self.prey()
                hunts += 1
                if self.target is None:                      # nothing to fight here: up and down the land around home
                    lost += 1
                    if not self.step(self.home[0] + (60 if (lost // 120) % 2 == 0 else -60), self.home[1] + (lost % 9 - 4) * 10):
                        self.key(".")
                elif max(abs(self.target[0] - g.x), abs(self.target[1] - g.y)) <= 1:
                    self.target = None
                    self.key("k")
                elif not self.step(*self.target):
                    self.key(".")


def day(seed: int, days: float, goal: int) -> dict:
    os.environ["WORLDGEN_SAVES"] = tempfile.mkdtemp()         # never touches the saves of whoever runs this
    p = Player(seed)
    p.play(round(days * 1440), goal)
    return {"seed": seed, "wiped": bool(p.g.over), "dead": sum(not m.alive for m in p.P), "levels": [m.level for m in p.P], "marks": p.marks,
            "day": round((p.g.clock.minutes - 480) / 1440, 1), **p.st}


def main() -> None:
    ap = parser(__doc__)
    ap.add_argument("--worlds", type=int, default=24, help="how many worlds, one party in each")
    ap.add_argument("--first", type=int, default=1)
    ap.add_argument("--seeds", type=int, nargs="+", help="these worlds instead")
    ap.add_argument("--days", type=float, default=1)
    ap.add_argument("--goal", type=int, default=0)
    args = ap.parse_args()
    rows = across(day, [(s, args.days, args.goal) for s in args.seeds or range(args.first, args.first + args.worlds)])
    print("world  days  fights  won  lost  fled  deaths  dead at the end  levels")
    for r in rows:
        print(f"{r['seed']:5} {r['day']:5} {r.get('fights', 0):7} {r.get('won', 0):4} {r.get('lost', 0):5} {r.get('fled', 0):5} {r.get('deaths', 0):7} "
              f"{r['dead']:16}  {r['levels']}" + ("  WIPED OUT" if r["wiped"] else "")
              + (f"  level: (day, fights) {r['marks']}" if args.goal else ""))
    print(f"{sum(r['wiped'] for r in rows)} of {len(rows)} parties wiped out; {sum(not r.get('fights') for r in rows)} fought nothing")


if __name__ == "__main__":
    main()
