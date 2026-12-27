"""Shops: buying and selling items, ammunition and potions.

A shop builds its stock from the item catalogue of the rules (``worldgen.rpg.items``)
at run time, so new items show up without a change here. What a shop carries
follows from its kind (weaponsmith, armourer, alchemist ...) and from the size
of its settlement: a village store has the basics, a city sells the good gear.

Prices start from ``Item.value``. A shop asks a markup, pays about half when it
buys, and both move a little with the Personality of the character who trades.
Like the traders of Wizardry VII, a shop has a purse of its own: it cannot buy
more than it has gold for, and it keeps what the party sold to it.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from ..core import py_rng
from ..rpg import bags
from ..rpg import items as catalogue
from ..rpg.beasts import heroes
from ..rpg.rules import clamp
from ..words import count as counted
from . import light, supplies

_RANGED_SKILLS = ("bow", "sling", "throwing", "firearms")


class ShopError(ValueError):
    """A trade that cannot happen; the message is fit for the game log."""


# ---------------------------------------------------------------- catalogue
def item_level(it) -> int:
    """Level 1 .. 20 of an item; derived from its price while the catalogue has no level."""
    level = getattr(it, "level", None)
    if level:
        return int(level)
    return clamp(1 + int(math.log2(max(1.0, it.value / 20.0)) * 1.6), 1, 20)


def bundle_of(it) -> int:
    """How many pieces a shop sells at once (arrows come by the quiver)."""
    return max(1, int(getattr(it, "bundle", 1) or 1))


def is_stackable(it) -> bool:
    return bool(getattr(it, "stackable", False))


def shop_kind_of(it) -> str:
    """Which kind of shop deals in an item."""
    if it.kind in ("trophy", "material"):
        return it.trade or "general"
    if getattr(it, "magical", False) or it.kind in ("scroll", "wand", "accessory", "instrument"):
        return "magic"
    if it.key == light.LANTERN:
        return "magic"
    if it.kind == "ammo" or (it.kind == "weapon" and it.skill in _RANGED_SKILLS):
        return "fletcher"
    if it.kind == "weapon":
        return "weapons"
    if it.kind in ("armor", "shield"):
        return "armor"
    if it.kind in ("potion", "bomb"):
        return "alchemist"
    return "general"


@dataclass(frozen=True)
class ShopKind:
    key: str
    name: str                 # "Weaponsmith"
    sign: str                 # used in shop names: "Forge"
    buys: tuple[str, ...]     # shop kinds of the goods it buys; empty = everything
    buy_rate: float = 0.5     # share of the value it pays


SHOP_KINDS = {k.key: k for k in (
    ShopKind("general", "General Store", "Goods", (), 0.4),
    ShopKind("weapons", "Weaponsmith", "Forge", ("weapons", "fletcher")),
    ShopKind("armor", "Armourer", "Armoury", ("armor",)),
    ShopKind("alchemist", "Alchemist", "Apothecary", ("alchemist",)),
    ShopKind("fletcher", "Fletcher", "Bowyery", ("fletcher",)),
    ShopKind("magic", "Talisman Pavilion", "Curios", ("magic", "alchemist")),
)}

# by settlement tier (1 village, 2 town, 3 city)
MAX_ITEM_LEVEL = {1: 4, 2: 10, 3: 20}
MARKUP = {1: 1.25, 2: 1.1, 3: 1.0}
PURSE = {1: 300, 2: 800, 3: 1500}         # gold a shop has to buy with; no single piece fetches more
PURSE_PER_DAY = {1: 150, 2: 400, 3: 500}  # how fast an emptied purse fills up again
PRESENCE = {1: 0.6, 2: 0.75, 3: 0.9}      # chance that a non-staple item is on the shelf this week
RARE = 0.3                                # ... times this for an enchanted one
BASICS_LEVEL = 2                          # a general store also carries everything up to this level
TRAVEL_LEVEL = 4                          # ... and potions and ammunition up to this level


def _sellable() -> list:
    return [it for it in catalogue.ITEMS if not getattr(it, "cursed", False) and it.value > 0
            and it.kind != "trophy"]


def is_staple(it) -> bool:
    """Staples are always on the shelf and are refilled every day."""
    return it.kind in ("potion", "ammo") or it.kind in ("bag", "light") or is_stackable(it) or item_level(it) <= BASICS_LEVEL


# --------------------------------------------------------------------- gold
def _members(party) -> list:
    return list(party.members if hasattr(party, "members") else party)


def total_gold(party) -> int:
    return sum(m.gold for m in _members(party))


def pay(party, amount: int, payer=None) -> dict[str, int]:
    """Take ``amount`` gold from the party: first from ``payer``, then from the others in marching order.

    Returns who paid how much (name -> gold)."""
    amount = int(amount)
    members = _members(party)
    if amount > sum(m.gold for m in members):
        raise ShopError(f"The party cannot afford {amount} gold.")
    order = ([payer] if payer is not None else []) + [m for m in members if m is not payer]
    shares: dict[str, int] = {}
    for m in order:
        part = min(m.gold, amount)
        if part > 0:
            m.gold -= part
            amount -= part
            shares[m.name] = shares.get(m.name, 0) + part
    return shares


def hand_gold(party, amount: int) -> None:
    """Share gold the party has received among the living."""
    alive = heroes(m for m in _members(party) if m.alive)
    for i, m in enumerate(alive):
        m.gold += amount // len(alive) + (i < amount % len(alive))


def shares_text(shares: dict[str, int], buyer: str | None) -> str:
    """" (Sil 10, Ol 5 chip in)" when others than the buyer paid, otherwise empty."""
    others = [f"{name} {gold}" for name, gold in shares.items() if name != buyer]
    return "" if not others else f" ({', '.join(others)} {'chip in' if len(others) > 1 else 'chips in'})" \
        if buyer else f" (paid by {', '.join(others)})"


def pool_gold(party, to) -> int:
    """Wizardry's POOL: everybody hands their gold to one character. Returns that character's gold."""
    to = to if not to.is_beast else heroes(_members(party))[0]
    for m in _members(party):
        if m is not to:
            to.gold += m.gold
            m.gold = 0
    return to.gold


def share_gold(party) -> int:
    """Split the party's gold evenly among the living; the remainder goes to the first. Returns each share."""
    members = _members(party)
    living = heroes([m for m in members if m.alive] or members)
    total = sum(m.gold for m in members)
    for m in members:
        m.gold = 0
    each, rest = divmod(total, len(living))
    for m in living:
        m.gold = each
    living[0].gold += rest
    return each


# ------------------------------------------------------- moving the goods
def _give(ch, it, pieces: int) -> None:
    if is_stackable(it) or pieces > 1 and _takes_count(ch):
        ch.give(it, count=pieces) if _takes_count(ch) else [ch.give(it) for _ in range(pieces)]
    else:
        for _ in range(pieces):
            ch.give(it)


def _takes_count(ch) -> bool:
    return hasattr(ch, "take")          # the loot rules: give/take/count with a count


def held(ch, it) -> int:
    """Pieces of an item a character carries without wearing them."""
    if hasattr(ch, "count") and is_stackable(it):
        return int(ch.count(it))
    return sum(1 for i in ch.inventory if i.key == it.key)


def _take(ch, it, pieces: int) -> None:
    if _takes_count(ch):
        removed = ch.take(it, count=pieces)
        if removed is not None and not removed:
            raise ShopError(f"{ch.name} does not carry {it.name}.")
        return
    for _ in range(pieces):
        ch.inventory.remove(next(i for i in ch.inventory if i.key == it.key))


@dataclass
class Receipt:
    action: str               # "buy" | "sell" | "service"
    item: str                 # item key or service name
    name: str
    pieces: int
    gold: int                 # what changed hands
    character: str
    text: str = ""
    shares: dict = field(default_factory=dict)     # name -> gold, who paid

    def to_dict(self) -> dict:
        return dict(self.__dict__)

    def __str__(self) -> str:
        return self.text


# --------------------------------------------------------------------- shop
@dataclass
class Shop:
    id: str                               # unique in the world: "<settlement id>:<kind>"
    kind: str                             # key of ``SHOP_KINDS``
    name: str
    tier: int = 2                         # 1 village, 2 town, 3 city
    seed: int = 0
    keeper: str = ""
    race: str = ""
    settlement: object = None             # id of the settlement
    position: tuple | None = None         # global voxel position of its building, once settlements place it
    clock: object = None                  # GameClock; without one the shop never restocks
    terms: object = None                  # function(shop) -> (factor on prices, factor on what it pays), see ``reputation``
    stock: dict = field(default_factory=dict)          # item key -> bundles on the shelf
    second_hand: dict = field(default_factory=dict)    # item key -> pieces bought from adventurers
    gold: int = 0
    quarter: str = ""                     # name of the quarter whose market this is, see ``relations.quarter_name``
    _day: int = 0

    def __post_init__(self):
        if self.kind not in SHOP_KINDS:
            raise ValueError(f"unknown shop kind {self.kind!r}")
        if not self._day:
            self.gold = self.gold or PURSE[self.tier]
            self._restock(self._today(), first=True)

    # ------------------------------------------------------------- stock
    @property
    def kind_name(self) -> str:
        return SHOP_KINDS[self.kind].name

    def _today(self) -> int:
        return self.clock.day if self.clock is not None else 1

    def carries(self, it) -> bool:
        """Whether this shop would ever put the item on its shelf."""
        if getattr(it, "cursed", False) or it.kind in ("trophy", "treasure") or it.value <= 0 or item_level(it) > MAX_ITEM_LEVEL[self.tier]:
            return False
        if shop_kind_of(it) == self.kind:
            return True
        if self.kind != "general" or getattr(it, "magical", False):
            return False
        return item_level(it) <= (TRAVEL_LEVEL if it.kind in ("potion", "ammo") else BASICS_LEVEL)

    def _shelf(self, week: int) -> dict:
        """The stock the shop aims for in a given week."""
        rng = py_rng("shop", self.seed, self.id, week)
        shelf = {}
        for it in _sellable():
            if not self.carries(it):
                continue
            if is_staple(it):
                shelf[it.key] = rng.randint(4, 9) + (4 if it.kind in ("ammo", supplies.KIND) else 0)
            elif getattr(it, "magical", False):
                if rng.random() < PRESENCE[self.tier] * RARE:      # enchanted pieces are the weekly specials
                    shelf[it.key] = 1
            elif rng.random() < PRESENCE[self.tier]:
                shelf[it.key] = rng.randint(1, 2)
        return shelf

    def _restock(self, day: int, first: bool = False) -> None:
        week, last_week = (day - 1) // 7, (self._day - 1) // 7
        shelf = self._shelf(week)
        if first or week != last_week:
            self.stock = dict(shelf)                      # new week: the caravan came through
        else:
            for key, n in shelf.items():                  # new day: the staples are refilled
                if is_staple(catalogue.item(key)):
                    self.stock[key] = max(self.stock.get(key, 0), n)
        if self.gold < PURSE[self.tier]:                  # what the party paid in stays, the rest comes back slowly
            self.gold = min(PURSE[self.tier], self.gold + PURSE_PER_DAY[self.tier] * max(0, day - self._day))
        self._day = day

    def refresh(self) -> None:
        """Restock if a new day has begun. Called by every method that looks at the shelf."""
        day = self._today()
        if day > self._day:
            self._restock(day)

    # ------------------------------------------------------------ prices
    def _terms(self, which: int) -> float:
        return self.terms(self)[which] if self.terms is not None else 1.0

    @staticmethod
    def haggle(ch) -> float:
        """Price factor from the Personality of the trading character: 0.92 (charming) .. 1.08."""
        per = ch.attr("per") if ch is not None and hasattr(ch, "attributes") else 10
        return 1.0 - clamp((per - 10) * 0.01, -0.08, 0.08)

    def price(self, it, buyer=None, second_hand: bool = False, party=None) -> int:
        """Gold for one bundle of the item (one piece if it is second hand).

        Supplies cost more the higher the level of the ``party`` (without one: of the buyer)."""
        it = catalogue.item(it) if isinstance(it, str) else it
        pieces = 1 if second_hand else bundle_of(it)
        value = it.value
        if it.kind == supplies.KIND and (party is not None or buyer is not None):
            value = supplies.value(party if party is not None else [buyer])
        return max(1, math.ceil(value * pieces * MARKUP[self.tier] * self.haggle(buyer) * self._terms(0) - 1e-9))

    def offer(self, it, seller=None, pieces: int = 1, party=None) -> int:
        """Gold the shop pays for ``pieces`` of an item; 0 if it does not want it.

        A piece never fetches more than the full purse of the shop, so great finds sell best in cities.
        With ``party``, what it made itself fetches only the price of the materials, and is sold first."""
        it = catalogue.item(it) if isinstance(it, str) else it
        kind = SHOP_KINDS[self.kind]
        if getattr(it, "cursed", False) or it.value <= 0:
            return 0
        if kind.buys and shop_kind_of(it) not in kind.buys:
            return 0
        own = party.made_worth(it.key)[:pieces] if hasattr(party, "made_worth") else []
        rate = kind.buy_rate * (2.0 - self.haggle(seller)) * self._terms(1)
        each = min(it.value * rate, PURSE[self.tier])
        if not own:
            return int(each * pieces)
        return max(1, int(sum(min(w * rate, each) for w in own) + each * (pieces - len(own))))

    def listing(self, buyer=None, party=None) -> list[dict]:
        """The shelf as plain data for a user interface, supplies and bags on top, then cheapest first within each kind.

        With ``party``, ``affordable`` counts the pooled gold, as ``buy`` does; ``needs_pool`` marks
        what the buyer can only get if the others chip in. Without it only the buyer's gold counts.
        """
        self.refresh()
        own = buyer.gold if buyer is not None else None
        gold = total_gold(party) if party is not None else own
        rows = []
        for source, second in ((self.stock, False), (self.second_hand, True)):
            for key, n in source.items():
                if n <= 0 or key not in catalogue.ITEM_BY_KEY:
                    continue
                it = catalogue.item(key)
                price = self.price(it, buyer, second, party)
                rows.append({
                    "key": key, "name": it.name, "kind": it.kind, "price": price,
                    "pieces": 1 if second else bundle_of(it), "stock": n, "second_hand": second,
                    "level": item_level(it), "weight": it.weight, "description": it.description,
                    "usable": bool(buyer.can_use(it)) if buyer is not None and hasattr(buyer, "can_use") else True,
                    "affordable": gold is None or gold >= price,
                    "needs_pool": own is not None and gold >= price > own})
        return sorted(rows, key=lambda r: (r["kind"] not in (supplies.KIND, light.KIND), r["kind"] != "bag", r["kind"], r["price"], r["name"], r["second_hand"]))

    def buying(self, seller, party=None) -> list[dict]:
        """What the shop would pay for each thing the character carries (not what is worn).
        ``made``: the next piece sold counts as self-made, see ``offer``."""
        seen, rows = set(), []
        carried = list(seller.inventory)
        carried += [catalogue.item(k) for k, n in getattr(seller, "ammo", {}).items()
                    if n > 0 and k in catalogue.ITEM_BY_KEY]
        for it in carried:
            if it.key in seen:
                continue
            seen.add(it.key)
            each = self.offer(it, seller, party=party)
            if each > 0:
                rows.append({"key": it.key, "name": it.name, "kind": it.kind, "held": held(seller, it), "offer": each,
                             "made": bool(hasattr(party, "made_worth") and party.made_worth(it.key))})
        return sorted(rows, key=lambda r: (r["kind"], r["name"]))

    # ------------------------------------------------------------- trade
    def buy(self, party, buyer, key: str, count: int = 1, pool: bool = True, second_hand: bool | None = None) -> Receipt:
        """``buyer`` buys ``count`` bundles of an item. With ``pool`` the rest of the party chips in.

        Supplies are spread over all packs then, and the shop sells no more than fit in.
        ``second_hand``: None takes from the regular shelf first, True/False forces one of the two.
        """
        self.refresh()
        it = catalogue.item(key)
        if count < 1:
            raise ShopError("Nothing to buy.")
        if second_hand is None:
            second_hand = self.stock.get(key, 0) < count and self.second_hand.get(key, 0) >= count
        shelf = self.second_hand if second_hand else self.stock
        if shelf.get(key, 0) < count:
            raise ShopError(f"{self.name} has no{' more' if shelf.get(key, 0) else ''} {it.name}.")
        cost = self.price(it, buyer, second_hand, party) * count
        have = total_gold(party) if pool else buyer.gold
        if cost > have:
            raise ShopError(f"{it.name} costs {cost} gold; {buyer.name if not pool else 'the party'} has {have}.")
        pieces = count * (1 if second_hand else bundle_of(it))
        spread = (it.kind == supplies.KIND or it.key == light.TORCH) and pool      # the whole party carries what it will eat and burn
        if spread and supplies.room(party, it) < pieces:
            raise ShopError(f"The packs are full: no room for {_count_name(it, pieces)}.")
        if not spread and hasattr(buyer, "room_for") and buyer.room_for(it) < pieces:
            raise ShopError(f"{buyer.name} already uses {bags.BAGS_WORN} bags. Sell one first." if it.kind == "bag" else
                            f"{buyer.name} has no room for {_count_name(it, pieces)}.")
        shares = pay(party if pool else [buyer], cost, buyer)
        if spread:
            supplies.stow(party, it, pieces)
        else:
            _give(buyer, it, pieces)
        shelf[key] -= count
        if not shelf[key]:
            del shelf[key]
        if it.kind != "bag":                 # that gold goes to the maker of the bag, not into the till
            self.gold += cost
        return Receipt("buy", key, it.name, pieces, cost, buyer.name,
                       f"{buyer.name} buys {_count_name(it, pieces)} for {cost} gold"
                       f"{shares_text(shares, buyer.name)}."
                       + ("" if not spread else f" The party has {supplies.text(party) if it.kind == supplies.KIND else counted(light.have(party, it.key), 'torch')}."), shares)

    def sell(self, party, seller, key, count: int = 1) -> Receipt:
        """``seller`` sells ``count`` pieces of something carried (not worn) to the shop."""
        it = catalogue.item(key) if isinstance(key, str) else key
        if count < 1:
            raise ShopError("Nothing to sell.")
        if held(seller, it) < count:
            raise ShopError(f"{seller.name} does not carry {_count_name(it, count)}.")
        if getattr(it, "cursed", False):
            raise ShopError(f"{self.name} will not touch the cursed {it.name}.")
        if it.kind == "bag" and not bags.can_spare(seller, it):
            raise ShopError(f"{seller.name} needs the {it.name} for what is in it.")
        gold = self.offer(it, seller, count, party)
        if gold <= 0:
            raise ShopError(f"{self.name} does not deal in {it.name}.")
        self.refresh()
        if gold > self.gold:
            raise ShopError(f"{self.name} has only {self.gold} gold left. It takes in more every day.")
        if hasattr(party, "forget_made"):
            party.forget_made(it.key, count)
        _take(seller, it, count)
        seller.gold += gold
        self.gold -= gold
        if it.kind != "trophy":             # hides and glands go to the workshop, not back on the shelf
            self.second_hand[it.key] = self.second_hand.get(it.key, 0) + count
        return Receipt("sell", it.key, it.name, count, gold, seller.name,
                       f"{seller.name} sells {_count_name(it, count)} for {gold} gold.")

    def sell_trophies(self, party, keep: dict | None = None) -> list[Receipt]:
        """Everybody empties the hunting bag: sells every trophy this shop wants, dearest first,
        until its purse is empty. ``keep``: item key -> pieces the party holds back. Raises ``ShopError`` when nothing could be sold."""
        self.refresh()
        bag, keep = [], dict(keep or {})
        for m in _members(party):
            for it, n in m.stacks() if m.alive else ():
                if it.kind == "trophy":
                    held = min(n, keep.get(it.key, 0))
                    keep[it.key] = keep.get(it.key, 0) - held
                    if n > held:
                        bag.append((self.offer(it, m), m, it, n - held))
        bag = sorted((b for b in bag if b[0] > 0), key=lambda b: -b[0])
        if not bag:
            raise ShopError(f"The party has no trophies {self.name} wants." + (" Some are kept for a quest." if any(keep or ()) else ""))
        receipts = []
        for _, m, it, n in bag:
            while n > 0 and self.offer(it, m, n) > self.gold:
                n -= 1
            if n > 0:
                receipts.append(self.sell(party, m, it.key, n))
        if not receipts:
            raise ShopError(f"{self.name} has only {self.gold} gold left. It takes in more every day.")
        return receipts

    # ----------------------------------------------------------- service
    def uncurse_price(self, ch) -> int:
        return math.ceil(100 * ch.level * MARKUP[self.tier] * self._terms(0) - 1e-9)

    def uncurse(self, party, ch) -> Receipt:
        """Remove Curse as a service of the magic shop (needs the loot rules' ``remove_curse``)."""
        if self.kind != "magic" or not hasattr(ch, "remove_curse"):
            raise ShopError(f"{self.name} cannot lift curses.")
        cost = self.uncurse_price(ch)
        if cost > total_gold(party):
            raise ShopError(f"Lifting the curse costs {cost} gold; the party has {total_gold(party)}.")
        pay(party, cost, ch)
        ch.remove_curse()
        self.gold += cost
        return Receipt("service", "remove_curse", "Remove Curse", 1, cost, ch.name,
                       f"{self.keeper or self.name} lifts the curse from {ch.name} for {cost} gold.")

    # -------------------------------------------------------------- save
    def to_dict(self) -> dict:
        return {"id": self.id, "kind": self.kind, "name": self.name, "tier": self.tier, "keeper": self.keeper,
                "race": self.race, "settlement": self.settlement, "position": self.position,
                "stock": dict(self.stock), "second_hand": dict(self.second_hand), "gold": self.gold, "day": self._day}

    def load(self, data: dict) -> None:
        """Restore the changing part (shelf, purse) from ``to_dict``."""
        self.stock = {k: int(v) for k, v in data.get("stock", {}).items()}
        self.second_hand = {k: int(v) for k, v in data.get("second_hand", {}).items()}
        self.gold = int(data.get("gold", self.gold))
        self._day = int(data.get("day", self._day))


def _count_name(it, pieces: int) -> str:
    return it.name if pieces == 1 else f"{pieces} x {it.name}"
