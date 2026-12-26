"""M1: a party's career from level 1 to 50 under the rules of the game.

    python tools/balance/career.py SEED [buy|craft] [--members 6] [--top 50]

The party goes on outings of about a dozen fights each: land of its level (until the land ends) or three floors of a
dungeon with their packs and chests, and a boss it is ready for. Between fights it heals by spell and camps on the
supplies it carries. Then it goes home: sells to shops with purses, raises its dead, buys ammunition, supplies, gear
and bags, and collects one quest. A wiped out party goes back to where it last left town, as a loaded game would.
"craft" also gathers, makes and enchants gear. Nobody but the automatic orders of the rules plays the fights.

What it leaves out: getting lost, traps, haggling, potions drunk in a fight, and who swaps gear with whom.
"""
from __future__ import annotations

import pickle
import random
from collections import Counter, defaultdict
from types import SimpleNamespace

from common import SNAP_LEVELS, parser, snapshot_file

from gameui.party import DEFAULT_PARTY
from worldgen import WorldConfig, rpg
from worldgen.core import py_rng
from worldgen.data import fauna as F
from worldgen.data.behavior import HOSTILE, behavior_of
from worldgen.dungeon import THEMES, generate_dungeon, make_boss, spawn_pack
from worldgen.dungeon.gen import BOSS_READY
from worldgen.play import supplies
from worldgen.play.clock import GameClock
from worldgen.play.rest import camp
from worldgen.play.services import CITY_ROOMS, SHOPS_BY_TIER, Inn
from worldgen.play.shops import MARKUP, Shop, ShopError, bundle_of, item_level, pay, shop_kind_of, total_gold
from worldgen.play.temple import Temple
from worldgen.play.trainers import FEE
from worldgen.play.waystones import WAYSTONE_RULES
from worldgen.quests import BOARD_KINDS, QUEST_RULES, QuestBook
from worldgen.rpg import bags, crafts, forge, loot
from worldgen.rpg.items import ITEM_BY_KEY, ITEMS
from worldgen.rpg.lineage import ANCESTOR
from worldgen.rpg.magic import cast_outside_combat
from worldgen.stages.fauna import pack_heads

SURFACE = [s for s in F.FAUNA if s.habitats and not s.benign and s.medium != F.WATER and behavior_of(s.key).temper == HOSTILE
           and not any(h.startswith("cavern") for h in s.habitats[:1])]
LAND_UNTIL = 20              # above this level the land has nothing for the party
LAND_SHARE = 0.5
PLACES = 3                   # settlements the party sells in, in turn
NIGHTS = 4                   # supplies it takes along, in full rests
TOLL_TILES = 15              # length of a journey by waystone, there and back once per outing
STONES_FROM = 5
QUEST_KINDS = BOARD_KINDS
BAG_SIZES = [s[0] for s in bags.SIZES]
GEAR_SLOTS = ("weapon", "torso", "offhand", "head", "legs", "hands", "feet")
INCOME = ("coin", "finds", "trophies", "quests", "made")
SPENDING = ("supplies", "temple", "bags", "gear", "crafters", "lessons", "waystones", "inn", "ammo")


def score(it) -> float:
    """How good a piece of gear is to the one who wears it."""
    if it.kind == "weapon":
        d = it.damage
        return d.n * (d.sides + 1) / 2 + d.bonus + it.bonus * 1.5 + it.to_hit / 10 if d else 0.0
    return it.ac + it.bonus + 0.5 * len(it.mods)


def is_gear(it) -> bool:
    return it.kind in ("weapon", "armor", "shield", "accessory") and not it.stackable


class Town:
    """The services of a settlement, without a world around it."""

    def __init__(self, sid: int, tier: int, clock):
        self.tier = tier
        self.shops = {k: Shop(f"{sid}:{k}", k, k, tier, sid, clock=clock, settlement=sid) for k in SHOPS_BY_TIER[tier]}
        self.temple = Temple(f"{sid}:temple", "Temple", tier, clock=clock)
        self.inn = Inn(f"{sid}:inn", "Inn", tier, rooms=CITY_ROOMS[:tier + 1])


class Career:
    def __init__(self, seed: int, mode: str = "buy", members: int = 6):
        self.seed, self.mode, self.rng = seed, mode, random.Random(seed)
        self.party = rpg.create_party(DEFAULT_PARTY[:members], seed=seed)
        self.clock = GameClock()
        self.towns = {t: [Town(100 * t + i, t, self.clock) for i in range(PLACES)] for t in (2, 3)}
        self.log: dict[int, Counter] = defaultdict(Counter)
        self.snaps: dict[int, bytes] = {}
        self.fights = self.outings = 0
        self.bosses: Counter = Counter()                    # (ten levels, won) -> fights with a boss at the end of three floors
        self.rested = 0                                     # spell points of the party after a good rest
        self.reached: dict[str, int] = {}                   # size of bag -> level at which everybody has three
        supplies.outfit(self.party)
        self.earned: dict[tuple, int] = {}                  # (level, source) -> gold, when the party last left town
        self.saved = pickle.dumps(self.party)

    @property
    def P(self):
        return self.party.members

    @property
    def level(self) -> int:
        return min(m.level for m in self.P)

    @property
    def L(self) -> Counter:
        return self.log[self.level]

    # ------------------------------------------------------------ outings ----
    def land(self, level: int) -> list:
        """Packs of the open country: species of the level, as many heads as such land has."""
        cfg, out = WorldConfig(), []
        for _ in range(self.rng.randint(9, 12)):
            near = [s for s in SURFACE if level - 2 <= s.level <= level] or [s for s in SURFACE if s.level <= level]
            s = self.rng.choice(near)
            n = pack_heads(cfg, s, self.rng.randint(*s.group), level, self.rng.random())
            n = max(1, round(min(n, 9) * (1 if len(self.P) > 3 else 0.7)))
            out.append(([rpg.MonsterTemplate.from_creature(s, level=max(s.level, level - 1)).spawn_group(self.rng, n)], None))
        return out

    def dungeon(self, level: int) -> list:
        """Three floors for the level, their packs and chests, then the boss the party is ready for."""
        d = generate_dungeon(self.seed * 1000 + self.outings, max(1, level - 3), 3, self.rng.choice(sorted(THEMES)))
        out = []
        for f in d.floors:
            packs = [p for p in f.packs.values() if p.kind != "boss"] + list(f.wandering)[:2]
            chests = list(f.chests.values())
            for i, p in enumerate(packs):
                out.append((p, chests[i] if i < len(chests) else None))
        if level >= 5:
            out.append((make_boss(self.rng, 0, 0, level - BOSS_READY, d.theme), None))
        return out

    def outing(self) -> None:
        self.outings += 1
        level = self.level
        wild = level <= 3 or level <= LAND_UNTIL and self.rng.random() < LAND_SHARE
        for foes, chest in self.land(level) if wild else self.dungeon(level):
            boss = getattr(foes, "kind", "") == "boss"
            if boss:                                                    # the game stops the party at the door: it sleeps first
                self.recover(ready=0.9)
            if not isinstance(foes, list):
                foes = spawn_pack(foes, self.rng, sum(m.alive for m in self.P), members=len(self.P))
            stood = self.fight(foes, chest)
            self.bosses[(level - 1) // 10, stood] += boss
            if not stood:
                return
            if sum(not m.alive for m in self.P) >= 2 or not self.recover() or self.level >= self.top:
                break
        self.clock.advance_hours(12)
        self.quest(level)

    def fight(self, groups: list, chest=None) -> bool:
        L, before = self.L, self.level
        self.fights += 1
        r = rpg.Encounter(self.party, groups, seed=self.seed * 100000 + self.fights).run()
        self.clock.advance(40)
        L["fights"] += 1
        L["rounds"] += r.rounds
        L["deaths"] += sum(not m.alive for m in self.P)
        if r.winner != "party":
            L["lost" if r.winner else "draw"] += 1
            if r.winner:                                            # nothing of this outing has happened
                self.party = pickle.loads(self.saved)
                for l, c in self.log.items():
                    c.update({k: self.earned.get((l, k), 0) - c[k] for k in INCOME})
                return False
        else:
            L["won"] += 1
            L["coin"] += r.gold
            L["found"] += sum(it.value * n for it, n, _ in r.loot)
        if chest is not None:
            drop = loot.treasure_chest(chest.level, self.rng, chest.rich)
            L["coin"] += drop.gold
            self.P[0].gold += drop.gold
            for it, n in drop.items:
                L["found"] += it.value * n
                loot.hand_out([m for m in self.P if m.alive], it, n)
        self.make_room(L)
        if self.level != before:
            for k in SNAP_LEVELS:
                if before < k <= self.level:
                    self.snaps[k] = pickle.dumps(self.party)
        return True

    def spare(self, m, it) -> bool:
        """Whether a carried thing is only there to be sold."""
        if it.kind in ("bag", "supply"):
            return False
        if it.kind == "material" and self.mode == "craft":             # what it can still use, and not hundreds of it
            return it.level < self.level - 12 or crafts.held(self.party, it.key) > 12
        if it.kind == "ammo":
            w = m.equipment.get("weapon")
            return w is None or w.ammo != it.ammo
        if it.kind == "potion":
            return False if it.level <= 6 and m.count(it.key) <= 3 else True
        return it not in m.equipment.values()

    @staticmethod
    def density(it) -> float:
        return it.value * bags.stack_of(it) / bags.slots_each(it)

    def make_room(self, L: Counter) -> None:
        """What found no room takes the place of cheaper things; the rest stays behind."""
        waiting = [(ITEM_BY_KEY[k], n) for m in self.P for k, n in m.left.items() if n > 0]
        for m in self.P:
            m.left.clear()
        alive = [m for m in self.P if m.alive]
        for it, n in sorted(waiting, key=lambda t: -self.density(t[0])):
            for _ in range(12):
                rest = sum(k for who, k in loot.hand_out(alive, it, n, leave=False) if who is None)
                if not rest:
                    n = 0
                    break
                n = rest
                cheap = min(((self.density(x), i, x, k) for i, m in enumerate(alive) for x, k in bags.carried(m).values() if self.spare(m, x)),
                            key=lambda t: t[:2], default=None)
                if cheap is None or cheap[0] >= self.density(it):
                    break
                _, i, x, k = cheap
                k = min(k, bags.stack_of(x))
                alive[i].take(x, k)
                L["left"] += x.value * k
            L["left"] += it.value * n

    def recover(self, ready: float = 0.65) -> bool:
        """Heal by spell, then camp until ``ready`` of the hit points are there. False when the party has to go home."""
        alive = [m for m in self.P if m.alive]
        share = lambda: sum(m.hp for m in alive) / sum(m.max_hp for m in alive)          # noqa: E731
        points = lambda: sum(m.spell_points(r) for m in alive if m.spells for r in rpg.REALMS)        # noqa: E731
        for m in alive:
            for s in [rpg.SPELL_BY_KEY[k] for k in m.spells]:
                while s.kind == "heal" and not s.hostile and m.can_act and m.spell_points(s.realm) >= 3 * s.cost:
                    hurt = min(alive, key=lambda x: x.hp / x.max_hp)
                    if hurt.hp > 0.7 * hurt.max_hp:
                        break
                    was = hurt.hp
                    cast_outside_combat(m, s, 1, target=hurt, party=self.party)
                    if hurt.hp <= was:
                        break
        tired = self.rested and points() < (0.75 if ready > 0.65 else 0.25) * self.rested
        for _ in range(6):
            if share() >= ready and not tired:
                return True
            if supplies.nights(self.party) < 1:
                return False
            camp(self.party, self.clock, danger=self.level)
            self.L["nights"] += 1
            tired = False
            self.rested = max(self.rested, points())
        return share() >= 0.5

    def quest(self, level: int) -> None:
        kind = self.rng.choice(QUEST_KINDS)
        base, per_level = next(g[1:] for g in QUEST_RULES.gold if g[0] == kind)
        gold = round(base + per_level * level)
        xp = dict(QUEST_RULES.monsters)[kind] * rpg.MonsterTemplate.derive("quest", level, group=(2, 3)).xp
        for uid, part in QuestBook.shares(SimpleNamespace(xp=xp, level=level), self.party).items():
            next(m for m in self.P if m.uid == uid).gain_xp(part)
        self.P[0].gold += gold
        self.L["quests"] += gold

    # --------------------------------------------------------------- town ----
    def pay(self, what: str, gold: int, reserve: int = 0) -> bool:
        gold = int(gold)
        if total_gold(self.party) - reserve < gold:
            return False
        pay(self.party, gold)
        self.L[what] += gold
        return True

    def home(self) -> None:
        tier = 2 if self.level < 10 else 3
        town = self.town = self.towns[tier][self.outings % PLACES]
        if self.level >= STONES_FROM:
            self.pay("waystones", 2 * (WAYSTONE_RULES.base_toll + WAYSTONE_RULES.toll_per_tile * TOLL_TILES))
        self.dress()
        self.sell(town)
        for m in sorted((m for m in self.P if not m.alive), key=lambda m: m.level):
            try:
                self.L["temple"] += town.temple.raise_dead(self.party, m).gold
            except ShopError:
                self.L["unpaid"] += 1
        room = "room" if self.level > 1 else "common"
        try:
            self.L["inn"] += town.inn.stay(self.party, self.clock, room).cost
        except ShopError:
            town.inn.stay(self.party, self.clock, "stable")
        for m in self.P:
            if m.alive:
                m.conditions.clear()
        self.choices()
        self.provisions()
        self.reserve = 200 + 2 * town.temple.price(max(self.P, key=lambda m: m.level))
        self.lessons()
        if self.mode == "craft":
            self.craft()
        self.gear(tier)
        self.bags(tier)
        self.L["gold"] = total_gold(self.party)
        self.earned = {(l, k): c[k] for l, c in self.log.items() for k in INCOME}
        self.saved = pickle.dumps(self.party)

    def sell(self, town: Town) -> None:
        """Dearest first, each piece where it fetches most, until the purses are empty."""
        for shop in town.shops.values():
            shop.refresh()
        goods = [(it, m) for m in self.P for it, n in bags.carried(m).values() for _ in range(n) if self.spare(m, it)]
        for it, m in sorted(goods, key=lambda t: -t[0].value):
            offers = [(s.offer(it, m, party=self.party), k) for k, s in town.shops.items() if not it.cursed]
            for gold, k in sorted(offers, reverse=True):
                if gold <= 0 or gold > town.shops[k].gold:
                    continue
                own = bool(self.party.made_worth(it.key))
                try:
                    town.shops[k].sell(self.party, m, it)
                except ShopError:
                    continue
                self.L["made" if own else "trophies" if it.kind in ("trophy", "material") else "finds"] += gold
                break
            else:
                if it.cursed or it.value < 10:                              # nobody wants it: away with it
                    m.take(it, 1)

    def dress(self) -> None:
        """Everybody puts on the best the party has found; what comes off is for sale."""
        for _ in range(60):
            best = None
            for giver in self.P:
                for it in giver.inventory:
                    if not is_gear(it) or it.cursed or it in giver.equipment.values():
                        continue
                    for m in self.P:
                        gain, slot = self.gain(m, it)
                        if gain > 0 and (best is None or gain > best[0]):
                            best = gain, giver, m, it, slot
            if best is None:
                return
            _, giver, m, it, slot = best
            giver.take(it, 1)
            m.give(it, 1)
            try:
                m.equip(it, slot) if slot in ("offhand", "accessory2") else m.equip(it)
            except ValueError:
                m.take(it, 1)

    def gain(self, m, it) -> tuple[float, str]:
        """(how much better the piece is than what is worn, slot)."""
        if not m.can_use(it):
            return 0.0, ""
        slots = [it.slot] + (["accessory2"] if it.slot == "accessory" else [])
        if it.kind == "shield":
            w = m.equipment.get("weapon")
            if w is not None and (w.hands == 2 or w.ammo):
                return 0.0, ""
            slots = ["offhand"]
        best = 0.0, ""
        for slot in slots:
            cur = m.equipment.get(slot)
            if cur is not None and cur.cursed:
                continue
            if it.kind == "weapon" and (cur is None or cur.skill != it.skill or bool(cur.ammo) != bool(it.ammo) or cur.hands != it.hands):
                continue
            best = max(best, (score(it) - (score(cur) if cur else 0.0), slot))
        return best

    def choices(self) -> None:
        """Path and trials, as a player who reads the screens would take them."""
        for m in self.P:
            if m.path is None and m.path_options():
                craft = {*m.cls.primary, *m.cls.spellbooks}
                m.choose_path(max(m.path_options(), key=lambda p: (sum(s in craft for s in p.skills),
                                                                   sum(m.cls.may_learn(s) for s in p.skills))).key)
            if m.seeks_ancestor and self.level >= 40:
                m.insights.add(ANCESTOR)
            while m.body_obstacle(self.P) is None:
                options = [o["key"] for o in m.body_options()]
                m.train_body(next((k for k in options if k in m.techniques), options[0]), self.P)
            for s in list(m.skills):
                if m.tier_obstacle(s) == "needs a trial":
                    m.insights.add(f"{m.next_tier(s).key}:{s}")
                    if m.tier_obstacle(s) is None:
                        m.open_tier(s)

    def lessons(self) -> None:
        for m in self.P:
            for s in list(m.skills):
                if m.tier_obstacle(s) == "needs a trainer" and self.pay("lessons", FEE, self.reserve):
                    m.open_tier(s, trainer=True)

    def provisions(self) -> None:
        for m in self.P:
            w = m.equipment.get("weapon")
            if w is None:
                spare = [it for it in m.inventory if it.kind == "weapon" and m.can_use(it) and not it.cursed]
                if spare:
                    m.equip(max(spare, key=score))
                    w = m.equipment.get("weapon")
            if w is None:
                continue
            if w.ammo:
                kinds = [it for it in ITEMS if it.kind == "ammo" and it.ammo == w.ammo]
                it, have, want = min(kinds, key=lambda it: it.value), sum(m.count(i.key) for i in kinds), 60
            elif w.stackable:
                it, have, want = w, m.count(w.key), 20
            else:
                continue
            while have < want and m.room_for(it) >= bundle_of(it) and self.pay("ammo", it.value * bundle_of(it)):
                m.give(it, bundle_of(it))
                have += bundle_of(it)
        want = NIGHTS * len(self.P) - supplies.portions(self.party)
        price = self.town.shops["general"].price(supplies.STAPLE, self.P[0], party=self.party)
        bundle = bundle_of(ITEM_BY_KEY[supplies.STAPLE])                 # what the price is for
        for _ in range(-(-want // bundle) if want > 0 else 0):
            if supplies.room(self.party) < bundle or not self.pay("supplies", price):
                break
            supplies.stow(self.party, ITEM_BY_KEY[supplies.STAPLE], bundle)

    def offers(self, tier: int):
        """(member, slot, item) of the best catalogue piece for every slot that would be better than what is worn."""
        for m in self.P:
            for slot in GEAR_SLOTS:
                fits = [(gain, it) for it in CATALOGUE if it.level <= min(self.level + 1, {2: 10, 3: 20}[tier]) and
                        (it.slot == slot or slot == "offhand" and it.kind == "shield")
                        for gain, s in [self.gain(m, it)] if gain > 0]
                if fits:
                    yield m, slot, max(fits, key=lambda t: t[0])[1]

    def gear(self, tier: int) -> None:
        for m, slot, it in list(self.offers(tier)):
            old = m.equipment.get(slot)
            if m.room_for(it) and self.pay("gear", it.value * MARKUP[tier], self.reserve):
                m.give(it, 1)
                m.equip(it, slot) if slot == "offhand" else m.equip(it)
                self.L["gear_bought"] += 1
                if old is not None:
                    shop = self.town.shops.get(shop_kind_of(old))
                    if shop is not None and 0 < shop.offer(old, m) <= shop.gold and m.count(old):
                        self.L["finds"] += shop.sell(self.party, m, old).gold

    def bags(self, tier: int) -> None:
        """The next size for everybody, one bag at a time, once nothing better to wear is on sale."""
        if any(True for _ in self.offers(tier)):
            self.dear = max(it.value for _, _, it in self.offers(tier))
            return
        size = {b[0]: i for i, b in enumerate(bags.SIZES)}
        shop = self.town.shops["magic"] if tier == 3 else self.town.shops["general"]
        while True:
            worn = {m.uid: sorted(size[b.key.split("_")[0]] for b in m.inventory if b.kind == "bag") for m in self.P}
            done = min((min(w) + 1 if len(w) == bags.BAGS_WORN else 0) for w in worn.values())
            if done:
                self.reached.setdefault(BAG_SIZES[done - 1], self.level)
            if done == len(BAG_SIZES):
                self.dear = 0
                return
            it = ITEM_BY_KEY[f"{BAG_SIZES[done]}_spatial_bag"]
            self.dear = it.value
            if item_level(it) > {2: 10, 3: 20}[tier]:
                return
            m = next(m for m in self.P if len(worn[m.uid]) < bags.BAGS_WORN or worn[m.uid][0] < done)
            old = None
            if len(worn[m.uid]) == bags.BAGS_WORN:
                old = ITEM_BY_KEY[f"{BAG_SIZES[worn[m.uid][0]]}_spatial_bag"]
            back = min(old.value // 2, shop.gold) if old is not None else 0
            if not self.pay("bags", it.value * MARKUP[tier], self.reserve):
                return
            if old is not None:
                m.take(old, 1)
                self.P[0].gold += back
                self.L["bags"] -= back
            m.give(it, 1)

    # ------------------------------------------------------------- crafts ----
    def craft(self) -> None:
        """Better pieces for everybody from what the party has gathered, by its own hand or a hired one."""
        P, rng = self.P, self.rng
        maker = {"smithing": P[0], "leatherworking": P[1 % len(P)], "brewing": P[2 % len(P)], "enchanting": P[4 % len(P)],
                 "mining": P[0], "herbalism": P[1 % len(P)]}
        for _ in range(3):                                         # nodes on the way
            it, n = loot.random_material(self.level, rng, ("ore", "herb", "essence", "gem"))
            loot.hand_out(P, it, n, leave=False)
            crafts.practise(maker["mining"], "mining", it.level, rng)
        for skill, who in maker.items():
            for _ in range(4):                                     # work for its own sake
                crafts.practise(who, skill, max(1, min(self.level + 4, 48, round((who.skill(skill) - 2) / 1.6))), rng)
            t = who.next_tier(skill)
            if t and who.tier_obstacle(skill) is None and who.skill_points >= who.tier_price(skill):
                who.open_tier(skill)
        for key, stock in (("iron_ore", 10), ("coal", 10), ("wood", 5), ("fibre", 5)):
            lack = stock - crafts.held(self.party, key)
            if lack > 0 and self.pay("gear", ITEM_BY_KEY[key].value * lack, self.reserve):
                loot.hand_out(P, ITEM_BY_KEY[key], lack, leave=False)
        for m in P:
            for slot in GEAR_SLOTS + ("cloak",):
                cur = m.equipment.get(slot)
                if cur is None and slot in ("weapon", "offhand") or cur is not None and cur.cursed:
                    continue
                best = None
                for r in RECIPES.get(slot, ()):
                    if not 14 <= r.level <= self.level + 4 or any(crafts.held(self.party, k) < n for k, n in r.needs):
                        continue
                    gain, _ = self.gain(m, r.item)
                    if gain > (best[0] if best else 0.5):
                        best = gain, r
                if best:
                    r, who = best[1], maker[best[1].craft]
                    if crafts.outlook(self.party, who, r)["obstacle"] is None:
                        self.L["made_ok"] += crafts.craft(self.party, who, r, rng).ok
                    else:
                        h = crafts.hire(r, 3)
                        if not h["obstacle"] and self.pay("crafters", h["price"], self.reserve):
                            self.L["made_ok"] += crafts.craft(self.party, who, r, rng, skill=h["skill"]).ok
                elif cur is not None:
                    self.enchant(m, slot, cur, maker["enchanting"])
        self.dress()

    def enchant(self, m, slot: str, it, who) -> None:
        for r in ENCHANTMENTS:
            if r.change[0] != "plus" and (r.change[1] not in ("might", "health", "edge", "warding", "power")
                                          or forge.parts(it).rune not in ("", r.change[1])):
                continue
            if crafts.outlook(self.party, who, r)["obstacle"] is None and crafts.changed(r, it) is not None:
                self.L["enchanted"] += crafts.craft(self.party, who, r, self.rng, crafts.Target(m, it, slot)).ok
                return

    # ---------------------------------------------------------------- run ----
    def run(self, top: int, most: int = 2500) -> None:
        self.top = top
        self.dear = 0
        while self.level < top and self.fights < most:
            self.outing()
            self.home()
            if self.dear:
                self.log[self.level]["over"] = round(100 * total_gold(self.party) / self.dear)

    def report(self) -> None:
        print(f"== career seed {self.seed} {self.mode} members {len(self.P)}: {self.fights} fights, {self.outings} outings, "
              f"day {self.clock.day}, levels {[m.level for m in self.P]}")
        print("lvl fights  won lost deaths rounds nights |  " + " ".join(f"{k:>8}" for k in INCOME) + " | "
              + " ".join(f"{k:>8}" for k in SPENDING) + " |     gold  left%  gold/dearest%")
        for l, c in sorted(self.log.items()):
            if c["fights"]:
                print(f"{l:3} {c['fights']:5} {c['won']:4} {c['lost']:4} {c['deaths']:5} {c['rounds'] / c['fights']:6.1f} {c['nights']:5}  |  "
                      + " ".join(f"{c[k]:8}" for k in INCOME) + " | " + " ".join(f"{c[k]:8}" for k in SPENDING)
                      + f" | {c['gold']:8} {100 * c['left'] / max(1, c['found']):5.0f}  {c['over']:6}")
        print("bags for everybody at level", self.reached)
        print("bosses beaten: " + ", ".join(f"level {10 * b + 1}-{10 * b + 10} {self.bosses[b, True]} of {self.bosses[b, True] + self.bosses[b, False]}"
                                            for b in range(5) if self.bosses[b, True] + self.bosses[b, False]))
        for lo in range(1, 50, 10):
            band = sum((c for l, c in self.log.items() if lo <= l < lo + 10), Counter())
            earned = sum(band[k] for k in INCOME) or 1
            levels = len([l for l in self.log if lo <= l < lo + 10]) or 1
            print(f"level {lo:2}-{lo + 9}: fights a level {band['fights'] / levels:5.1f}, won {100 * band['won'] / max(1, band['fights']):4.0f} %, "
                  f"earned {earned:8} (" + ", ".join(f"{k} {100 * band[k] / earned:.0f} %" for k in INCOME)
                  + f"), supplies and temple {100 * (band['supplies'] + band['temple']) / earned:.0f} %, left {100 * band['left'] / max(1, band['found']):.0f} %")


CATALOGUE = [it for it in ITEMS if it.kind in ("weapon", "armor", "shield") and not it.bonus and not it.cursed
             and not it.stackable and it.value > 0 and "~" not in it.key]
RECIPES: dict[str, list] = defaultdict(list)
for _r in crafts.RECIPES.values():
    if _r.gear:
        RECIPES["offhand" if _r.item.kind == "shield" else _r.item.slot].append(_r)
ENCHANTMENTS = crafts.recipes("enchanting")[::-1]


def main() -> None:
    ap = parser(__doc__)
    ap.add_argument("seed", type=int)
    ap.add_argument("mode", nargs="?", choices=("buy", "craft"), default="buy")
    ap.add_argument("--members", type=int, default=6)
    ap.add_argument("--top", type=int, default=50)
    args = ap.parse_args()
    c = Career(args.seed, args.mode, args.members)
    c.run(args.top)
    c.report()
    args.out.mkdir(parents=True, exist_ok=True)
    snapshot_file(args.out, args.seed, args.mode, args.members).write_bytes(pickle.dumps(c.snaps))


if __name__ == "__main__":
    main()
