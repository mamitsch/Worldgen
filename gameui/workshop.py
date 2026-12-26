"""The crafting screen without its picture: what is picked, what can be made, and doing it. No pygame in here."""
from __future__ import annotations

from worldgen import rpg
from worldgen.core import py_rng
from worldgen.play import ShopError, pay
from worldgen.rpg import crafts

SALVAGE = "salvage"
TABS = [(k, rpg.SKILL_BY_KEY[k].name) for k in rpg.CRAFTS] + [(SALVAGE, "Take apart")]
GRADES = [(1, "Plain"), (2, "Silver"), (3, "Star iron"), (4, "Rune"), (5, "Adamant"), (6, "Aether"), (0, "Other")]


class Workshop:
    def __init__(self, game):
        self.game = game
        self.craft = "brewing"
        self.grade = 1                      # which gear is listed; 0: ammunition and other small things
        self.ready_only = False             # list only what can be made right now
        self.picked = 0                     # row of the list
        self.change = 0                     # row of the enchantments the picked piece takes
        self.scroll = 0
        self.tries = 0
        self.open(self.craft)

    # -------------------------------------------------------------- choices
    @property
    def party(self):
        return self.game.rpg

    @property
    def crafter(self):
        return self.game.member

    @property
    def tier(self) -> int:
        """Size of the settlement whose craftsmen and forge are at hand, 0 out in the wild."""
        g = self.game
        return g.town_here().tier if g.town_in_reach else 0

    def open(self, craft: str) -> None:
        """Turn to a craft, with the ablest member at the bench."""
        self.craft = craft
        self.picked = self.change = self.scroll = 0
        if craft != SALVAGE:
            self.game.active = self.party.members.index(crafts.best_crafter(self.party, craft))
        self.game.refresh()

    def show(self, grade: int) -> None:
        self.grade, self.picked, self.scroll = grade, 0, 0

    def pick(self, row: int) -> None:
        self.picked, self.change = row, 0

    @property
    def graded(self) -> bool:
        return self.craft in ("smithing", "leatherworking")

    def look(self, r) -> dict:
        return crafts.outlook(self.party, self.crafter, r, forge=self.tier > 0)

    def rows(self) -> list:
        """What the list shows: recipes, or the pieces that can be enchanted or taken apart."""
        if self.craft == SALVAGE:
            return [t for t in crafts.targets(self.party) if t.slot is None and crafts.salvage_of(t.item) is not None]
        if self.craft == "enchanting":
            return [t for t in crafts.targets(self.party) if self.changes(t)]
        rows = crafts.recipes(self.craft, self.grade if self.graded else None)
        return [r for r in rows if self.look(r)["obstacle"] is None] if self.ready_only else rows

    def changes(self, target) -> list:
        """The enchantments a piece takes: the next plus, and of every rune the next rank."""
        out, seen = [], set()
        for r in crafts.recipes("enchanting"):
            what = r.change[:-1]
            if what not in seen and crafts.changed(r, target.item) is not None:
                seen.add(what)
                out.append(r)
        return out

    def current(self) -> tuple:
        """(recipe or None, piece or None) that the screen is about."""
        rows = self.rows()
        if not rows:
            return None, None
        self.picked = max(0, min(self.picked, len(rows) - 1))
        row = rows[self.picked]
        if self.craft == SALVAGE:
            return None, row
        if self.craft == "enchanting":
            changes = self.changes(row)
            self.change = max(0, min(self.change, len(changes) - 1))
            return changes[self.change], row
        return row, None

    def hire(self, r) -> dict:
        """The craftsman of the settlement at hand: ``price``, ``obstacle``."""
        if not self.tier:
            return {"price": 0, "obstacle": "craftsmen for hire live in settlements"}
        h = crafts.hire(r, self.tier)
        lacks = self.look(r)["lacks"]
        if h["obstacle"] is None and lacks:
            h["obstacle"] = "the materials are yours to bring"
        elif h["obstacle"] is None and h["price"] > self.game.party_gold():
            h["obstacle"] = f"the party has only {self.game.party_gold()} gold"
        return h

    # ----------------------------------------------------------------- work
    @property
    def asks_owner(self) -> bool:
        """Whether what is picked makes something to wear or wield, so that the player says for whom."""
        r, _ = self.current()
        return r is not None and r.item is not None and r.item.slot is not None and not r.item.stackable and len(self.party.alive) > 1

    def lost_rune(self) -> str | None:
        """Name of the rune that the picked enchantment would replace."""
        r, target = self.current()
        return crafts.rune_lost(r, target.item) if r is not None and target is not None else None

    def ready(self, hired: bool = False) -> bool:
        """Whether the picked work can be done at all."""
        r, target = self.current()
        if r is None:
            return target is not None
        return (self.hire(r) if hired else self.look(r))["obstacle"] is None

    def make(self, hired: bool = False, to=None) -> None:
        """Do what is picked, by the active member or by the craftsman of the place. ``to``: who gets a new piece."""
        g = self.game
        r, target = self.current()
        if r is None and target is None:
            return
        self.tries += 1
        rng = py_rng("craft", g.cfg.seed, g.game_id, g.minutes, self.tries, r.key if r else target.item.key)
        try:
            if r is None:
                work = crafts.salvage(self.party, self.crafter, target, rng)
            elif hired:
                deal = self.hire(r)
                if deal["obstacle"]:
                    raise ValueError(f"{deal['obstacle']}")
                work = crafts.craft(self.party, self.crafter, r, rng, target, forge=True, skill=deal["skill"], to=to)
                pay(self.party, deal["price"], self.crafter)
                work.text += f" It costs {deal['price']} gold."
            else:
                work = crafts.craft(self.party, self.crafter, r, rng, target, forge=self.tier > 0, to=to)
        except (ValueError, ShopError) as err:
            text = str(err)
            g.say(text[:1].upper() + text[1:] + ".")
            return
        g.pass_time(work.minutes)
        g.say(work.text)
        g.refresh()
