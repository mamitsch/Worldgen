"""The window: map on the left half, party sheets in tabs on the right, log and action panel below."""
from __future__ import annotations

import pygame

from .game import Action, Game, default_actions, direction, nice
from . import combat
from .mapview import BattleView, LocalMap, WorldMap, creature_colour
from .party import ATTRIBUTES, EQUIP_SLOTS, REALMS, SKILL_CATEGORIES

TABS = ("Character", "Inventory", "Spellbook", "Skills", "Journal")
MIN_SIZE = (960, 600)

BG, PANEL, PANEL_HI = (22, 20, 18), (36, 32, 28), (58, 50, 40)
BORDER, TEXT, DIM, ACCENT = (96, 82, 62), (228, 218, 198), (150, 140, 122), (222, 176, 84)
C_HP, C_STAMINA, C_XP = (178, 60, 50), (88, 150, 84), (120, 110, 170)
C_REALM = {"Fire": (212, 92, 48), "Water": (70, 128, 200), "Air": (150, 200, 214), "Earth": (140, 150, 78),
           "Mental": (176, 110, 200), "Divine": (228, 208, 130)}
_MOVES = {pygame.K_UP: (0, -1), pygame.K_DOWN: (0, 1), pygame.K_LEFT: (-1, 0), pygame.K_RIGHT: (1, 0),
          pygame.K_w: (0, -1), pygame.K_s: (0, 1), pygame.K_a: (-1, 0), pygame.K_d: (1, 0),
          pygame.K_KP8: (0, -1), pygame.K_KP2: (0, 1), pygame.K_KP4: (-1, 0), pygame.K_KP6: (1, 0),
          pygame.K_KP7: (-1, -1), pygame.K_KP9: (1, -1), pygame.K_KP1: (-1, 1), pygame.K_KP3: (1, 1)}
_PAD = (("NW", -1, -1), ("N", 0, -1), ("NE", 1, -1), ("W", -1, 0), ("", 0, 0), ("E", 1, 0),
        ("SW", -1, 1), ("S", 0, 1), ("SE", 1, 1))


def layout(width: int, height: int) -> dict[str, pygame.Rect]:
    """Screen regions: the map takes the left half, the bottom strip holds log and actions."""
    bottom = max(176, int(height * 0.25))
    top = height - bottom
    half = width // 2
    return {"map": pygame.Rect(0, 0, half, top), "sheet": pygame.Rect(half, 0, width - half, top),
            "log": pygame.Rect(0, top, half, bottom), "actions": pygame.Rect(half, top, width - half, bottom)}


class App:
    def __init__(self, game: Game, size: tuple[int, int] = (1280, 800), actions: list[Action] | None = None):
        pygame.init()
        pygame.display.set_caption("Worldgen")
        self.screen = pygame.display.set_mode(size, pygame.RESIZABLE)
        pygame.key.set_repeat(220, 55)
        self.game = game
        self.actions = actions if actions is not None else default_actions()
        self.tab = 0
        self.local = LocalMap(game)
        self.worldmap = WorldMap(game)
        self.battleview = BattleView(game)
        self.log_scroll = 0
        self.running = True
        self.hits: list[tuple[pygame.Rect, object]] = []
        names = "dejavusans,verdana,arial,helvetica"
        self.fonts = {"small": pygame.font.SysFont(names, 13), "body": pygame.font.SysFont(names, 15),
                      "bold": pygame.font.SysFont(names, 15, bold=True), "title": pygame.font.SysFont(names, 19, bold=True)}
        self.rects = layout(*self.screen.get_size())

    # ---------------------------------------------------------- drawing ----
    def text(self, s: str, pos, font: str = "body", colour=TEXT, align: str = "left", max_width: int | None = None) -> int:
        f = self.fonts[font]
        if max_width is not None:
            while s and f.size(s)[0] > max_width:
                s = s[:-2].rstrip() + "…" if len(s) > 2 else ""
        img = f.render(s, True, colour)
        x, y = pos
        if align == "right":
            x -= img.get_width()
        elif align == "center":
            x -= img.get_width() // 2
        self.screen.blit(img, (x, y))
        return img.get_width()

    def wrap(self, s: str, width: int, font: str = "body") -> list[str]:
        f, lines, line = self.fonts[font], [], ""
        for word in s.split():
            trial = f"{line} {word}".strip()
            if line and f.size(trial)[0] > width:
                lines.append(line)
                line = word
            else:
                line = trial
        return lines + [line] if line else lines

    def paragraph(self, s: str, x: int, y: int, width: int, font: str = "body", colour=TEXT) -> int:
        for line in self.wrap(s, width, font):
            self.text(line, (x, y), font, colour)
            y += self.fonts[font].get_linesize()
        return y

    def panel(self, rect: pygame.Rect) -> None:
        pygame.draw.rect(self.screen, PANEL, rect)
        pygame.draw.rect(self.screen, BORDER, rect, 1)

    def bar(self, rect: pygame.Rect, value: float, maximum: float, colour) -> None:
        pygame.draw.rect(self.screen, (16, 14, 12), rect)
        if maximum > 0 and value > 0:
            pygame.draw.rect(self.screen, colour, (rect.x, rect.y, max(1, int(rect.w * min(1.0, value / maximum))), rect.h))
        pygame.draw.rect(self.screen, BORDER, rect, 1)

    def button(self, rect: pygame.Rect, label: str, on_click, hint: str = "", active: bool = False, dim: bool = False) -> None:
        hover = rect.collidepoint(pygame.mouse.get_pos())
        pygame.draw.rect(self.screen, PANEL_HI if (hover or active) else PANEL, rect, border_radius=4)
        pygame.draw.rect(self.screen, ACCENT if active else BORDER, rect, 1, border_radius=4)
        colour = DIM if dim else TEXT
        if hint:
            self.text(label, (rect.centerx, rect.centery - 16), "bold", colour, "center", rect.w - 6)
            self.text(hint, (rect.centerx, rect.centery + 2), "small", DIM, "center")
        else:
            h = self.fonts["bold"].get_height()
            self.text(label, (rect.centerx, rect.centery - h // 2), "bold", colour, "center", rect.w - 6)
        self.hits.append((rect, on_click))

    def draw(self) -> None:
        self.rects = layout(*self.screen.get_size())
        self.hits = []
        self.screen.fill(BG)
        self.draw_map(self.rects["map"])
        self.draw_sheet(self.rects["sheet"])
        self.draw_log(self.rects["log"])
        self.draw_actions(self.rects["actions"])

    # -------------------------------------------------------------- map ----
    def map_area(self) -> pygame.Rect:
        r = self.rects["map"]
        return pygame.Rect(r.x + 1, r.y + 30, r.w - 2, r.h - 31)

    def draw_map(self, rect: pygame.Rect) -> None:
        g = self.game
        self.panel(rect)
        area = self.map_area()
        if g.battle is not None:
            self.draw_battle(rect, area)
            return
        if g.mode == "local":
            self.local.draw(self.screen, area)
            where = g.place_name()
            biome = g.biome_name()
        else:
            self.worldmap.draw(self.screen, area)
            tile = g.world_cursor or g.tile_xy
            where = "World map: " + g.place_name(tile)
            biome = g.biome_name(tile)
        clock_w = self.text(g.clock(), (rect.right - 10, rect.y + 6), "body", DIM, "right")
        used = self.text(where, (rect.x + 10, rect.y + 5), "bold", ACCENT, max_width=rect.w - clock_w - 40)
        self.text(biome, (rect.x + 22 + used, rect.y + 6), "body", DIM, max_width=max(0, rect.w - clock_w - used - 50))
        self.hits.append((area, self.click_map))

    def draw_battle(self, rect: pygame.Rect, area: pygame.Rect) -> None:
        g, b = self.game, self.game.battle
        live = [(i, grp) for i, grp in enumerate(b.groups) if grp.alive]
        self.battleview.draw(self.screen, area, highlight=b.pending is not None, floor=area.bottom - 14 - 22 * len(live))
        clock_w = self.text(g.clock(), (rect.right - 10, rect.y + 6), "body", DIM, "right")
        title = {combat.ONGOING: f"Combat, round {b.encounter.round + 1}", combat.WON: "Victory",
                 combat.LOST: "Defeat", combat.FLED: "Escaped"}[b.state]
        used = self.text(title, (rect.x + 10, rect.y + 5), "bold", ACCENT)
        self.text(g.place_name(), (rect.x + 22 + used, rect.y + 6), "body", DIM, max_width=rect.w - clock_w - used - 50)
        y = area.bottom - 8 - 22 * len(live)                 # the groups by number, as on the Wizardry screen
        strip = pygame.Surface((area.w, 22 * len(live) + 12), pygame.SRCALPHA)
        strip.fill((14, 12, 10, 190))
        self.screen.blit(strip, (area.x, y - 6))
        for i, grp in live:
            row = pygame.Rect(area.x + 6, y, area.w - 12, 21)
            if b.pending is not None:
                self.list_row(row, False, lambda _pos, i=i: self.battle_target(i))
            self.text(f"{i + 1}", (row.x + 6, y + 2), "bold", ACCENT)
            self.text(grp.name, (row.x + 28, y + 2), "bold", TEXT, max_width=row.w - 260)
            self.text(f"{nice(grp.kind)}, level {grp.level}", (row.right - 6, y + 2), "body", DIM, "right")
            y += 22
        if b.pending is not None:
            for box, i in self.battleview.group_rects:
                self.hits.append((box, lambda _pos, i=i: self.battle_target(i)))
        if b.state != combat.ONGOING:
            banner = pygame.Rect(0, 0, 300, 54)
            banner.center = (area.centerx, area.y + area.h // 3)
            pygame.draw.rect(self.screen, PANEL, banner, border_radius=6)
            pygame.draw.rect(self.screen, ACCENT, banner, 2, border_radius=6)
            self.text(title, (banner.centerx, banner.y + 16), "title", ACCENT, "center")

    def battle_order(self, verb: str) -> None:
        g = self.game
        g.battle_events(g.battle.choose(verb, spell=g.selected_spell, item=g.selected_item))
        self.log_scroll = 0

    def battle_target(self, group: int) -> None:
        self.game.battle_events(self.game.battle.target(group))
        self.log_scroll = 0

    def battle_back(self) -> None:
        b = self.game.battle
        b.back()
        if b.current is not None:
            self.game.active = b.current

    def draw_orders(self, rect: pygame.Rect) -> None:
        """The action panel during a fight: the orders of the character whose turn it is."""
        g, b = self.game, self.game.battle
        self.panel(rect)
        inner = rect.inflate(-20, -20)
        if b.state != combat.ONGOING:
            self.text({combat.WON: "The fight is won.", combat.LOST: "The party was beaten.",
                       combat.FLED: "The party got away."}[b.state], (inner.x, inner.y), "title", ACCENT)
            self.button(pygame.Rect(inner.x, inner.y + 36, 180, 48), "Continue", lambda _pos: g.end_battle(), hint="ENTER")
            return
        i = b.current
        c = g.party[i]
        self.text(f"{c.name}'s orders", (inner.x, inner.y), "title", ACCENT)
        self.text(f"{c.race} {c.profession}, {c.hp} / {c.hp_max} hit points", (inner.right, inner.y + 3), "body", DIM, "right")
        y = inner.y + 32
        if b.pending is not None:
            what = c.spells[min(b.pending.spell, len(c.spells) - 1)].name if b.pending.verb == combat.SPELL else "Fight"
            self.text(f"{what}: pick the target group, by click or number.", (inner.x, y + 4), "body", TEXT)
            x = inner.x
            live = b.live_groups()
            tw = min(170, (inner.w - 110) // max(1, len(live)) - 6)
            for gi in live:
                self.button(pygame.Rect(x, y + 34, tw, 48), b.groups[gi].name, lambda _pos, gi=gi: self.battle_target(gi),
                            hint=str(gi + 1))
                x += tw + 6
            self.button(pygame.Rect(inner.right - 100, y + 34, 100, 48), "Back", lambda _pos: self.battle_back(), hint="BKSP")
            return
        verbs = b.verbs()
        labels = {combat.FIGHT: ("Fight", "F"), combat.PARRY: ("Parry", "P"), combat.SPELL: ("Spell", "S"),
                  combat.USE: ("Use", "U"), combat.RUN: ("Run", "R")}
        n = len(combat.VERBS) + 1
        bw = (inner.w - 6 * (n - 1)) // n
        for k, verb in enumerate(combat.VERBS):
            label, key = labels[verb]
            box = pygame.Rect(inner.x + k * (bw + 6), y, bw, 52)
            if verb in verbs:
                self.button(box, label, lambda _pos, verb=verb: self.battle_order(verb), hint=key)
            else:
                pygame.draw.rect(self.screen, BORDER, box, 1, border_radius=4)
                self.text(label, (box.centerx, box.centery - 9), "bold", (90, 84, 74), "center")
        if b.orders:
            self.button(pygame.Rect(inner.x + 5 * (bw + 6), y, bw, 52), "Back", lambda _pos: self.battle_back(), hint="BKSP")
        y += 62
        notes = []
        if c.spells:
            spell = c.spells[min(g.selected_spell, len(c.spells) - 1)]
            pool = c.spell_points.get(spell.realm, [0, 0])
            notes.append(f"Spell: {spell.name} ({spell.cost} of {pool[0]} {spell.realm} points)")
        if c.inventory:
            notes.append(f"Use: {c.inventory[min(g.selected_item, len(c.inventory) - 1)].name}")
        if notes:
            self.text("   ".join(notes) + ". Change it in the tabs above.", (inner.x, y), "small", DIM, max_width=inner.w)

    def click_map(self, pos) -> None:
        if self.game.mode == "local":
            self.game.look(*self.local.voxel_at(pos))
        else:
            tile = self.worldmap.tile_at(pos)
            if tile is not None:
                self.game.look_world(*tile)
        self.log_scroll = 0

    # ------------------------------------------------------------ sheet ----
    def draw_sheet(self, rect: pygame.Rect) -> None:
        g = self.game
        self.panel(rect)
        pad = 8
        n = len(g.party)
        cell_w = (rect.w - pad * (n + 1)) // max(1, n)
        for i, c in enumerate(g.party):                      # party strip: one cell per character
            cell = pygame.Rect(rect.x + pad + i * (cell_w + pad), rect.y + pad, cell_w, 58)
            active = i == g.active
            pygame.draw.rect(self.screen, PANEL_HI if active else BG, cell, border_radius=4)
            pygame.draw.rect(self.screen, ACCENT if active else BORDER, cell, 1, border_radius=4)
            self.text(f"{i + 1} {c.name}", (cell.x + 6, cell.y + 4), "bold", TEXT if c.alive else DIM, max_width=cell.w - 10)
            order = g.battle.orders.get(i) if g.battle is not None else None
            self.text(order.label(c) if order else f"{c.race} {c.profession}", (cell.x + 6, cell.y + 22), "small",
                      ACCENT if order else DIM, max_width=cell.w - 10)
            self.bar(pygame.Rect(cell.x + 6, cell.y + 40, cell.w - 12, 6), c.hp, c.hp_max, C_HP)
            self.bar(pygame.Rect(cell.x + 6, cell.y + 48, cell.w - 12, 5), c.stamina, c.stamina_max, C_STAMINA)
            self.hits.append((cell, lambda _pos, i=i: self.select_character(i)))
        y = rect.y + pad + 58 + pad
        tab_w = (rect.w - pad * 2) // len(TABS)
        for i, name in enumerate(TABS):
            self.button(pygame.Rect(rect.x + pad + i * tab_w, y, tab_w - 4, 28), name,
                        lambda _pos, i=i: setattr(self, "tab", i), active=i == self.tab)
        body = pygame.Rect(rect.x + pad, y + 36, rect.w - pad * 2, rect.bottom - y - 36 - pad)
        clip = self.screen.get_clip()
        self.screen.set_clip(body)
        (self.tab_character, self.tab_inventory, self.tab_spellbook, self.tab_skills, self.tab_journal)[self.tab](body)
        self.screen.set_clip(clip)

    def select_character(self, i: int) -> None:
        if self.game.battle is not None and self.game.battle.state == combat.ONGOING:
            return                                   # in a fight the sheet follows the character being ordered
        if 0 <= i < len(self.game.party):
            self.game.active = i
            self.game.selected_item = self.game.selected_spell = 0

    def stat_bar(self, label: str, value: int, maximum: int, x: int, y: int, width: int, colour) -> None:
        self.text(label, (x, y), "body", DIM)
        self.bar(pygame.Rect(x + 96, y + 3, width - 96 - 100, 12), value, maximum, colour)
        self.text(f"{value} / {maximum}", (x + width, y), "body", TEXT, "right")

    def tab_character(self, r: pygame.Rect) -> None:
        c = self.game.character
        self.text(c.name, (r.x, r.y), "title", ACCENT)
        self.text(f"Level {c.level} {c.race} {c.profession}", (r.right, r.y + 3), "body", TEXT, "right")
        y = r.y + 30
        for label, v, m, colour in (("Hit points", c.hp, c.hp_max, C_HP), ("Stamina", c.stamina, c.stamina_max, C_STAMINA),
                                    ("Experience", c.xp, c.xp_next, C_XP)):
            self.stat_bar(label, v, m, r.x, y, r.w, colour)
            y += 22
        y += 8
        col = (r.w - 24) // 2
        x2 = r.x + col + 24
        self.text("Attributes", (r.x, y), "bold", ACCENT)
        self.text("Spell points", (x2, y), "bold", ACCENT)
        ya = yb = y + 22
        for name in ATTRIBUTES:
            v = c.attributes.get(name, 0)
            self.text(name, (r.x, ya), "body", DIM)
            self.bar(pygame.Rect(r.x + 96, ya + 4, col - 96 - 34, 10), v, 20, ACCENT)
            self.text(str(v), (r.x + col, ya), "body", TEXT, "right")
            ya += 20
        for realm in REALMS:
            cur, top = c.spell_points.get(realm, [0, 0])
            self.text(realm, (x2, yb), "body", DIM if top else (90, 84, 74))
            self.bar(pygame.Rect(x2 + 62, yb + 4, col - 62 - 58, 10), cur, top, C_REALM[realm])
            self.text(f"{cur} / {top}" if top else "none", (x2 + col, yb), "body", TEXT if top else (90, 84, 74), "right")
            yb += 20
        yb += 8
        for label, value in (("Armor class", str(c.armor_class)), ("Gold", str(c.gold)),
                             ("Carried", f"{c.carried_weight():.1f} lb"), ("Condition", ", ".join(c.conditions) or "healthy")):
            self.text(label, (x2, yb), "body", DIM)
            self.text(value, (x2 + col, yb), "body", TEXT, "right")
            yb += 20
        y = max(ya, yb) + 10
        self.text("Equipment", (r.x, y), "bold", ACCENT)
        y += 22
        worn = c.equipment()
        for i, slot in enumerate(EQUIP_SLOTS):
            x = r.x if i % 2 == 0 else x2
            item = worn[slot]
            self.text(slot, (x, y), "body", DIM)
            self.text(item.name if item else "empty", (x + 70, y), "body", TEXT if item else (90, 84, 74), max_width=col - 70)
            if i % 2:
                y += 20

    def list_row(self, row: pygame.Rect, selected: bool, on_click) -> None:
        if selected:
            pygame.draw.rect(self.screen, PANEL_HI, row, border_radius=3)
            pygame.draw.rect(self.screen, ACCENT, row, 1, border_radius=3)
        elif row.collidepoint(pygame.mouse.get_pos()):
            pygame.draw.rect(self.screen, (46, 41, 35), row, border_radius=3)
        self.hits.append((row, on_click))

    def tab_inventory(self, r: pygame.Rect) -> None:
        g, c = self.game, self.game.character
        self.text(f"{c.name}'s pack", (r.x, r.y), "title", ACCENT)
        self.text(f"{c.carried_weight():.1f} lb    {c.gold} gold", (r.right, r.y + 3), "body", TEXT, "right")
        y = r.y + 32
        for label, x, align in (("Item", r.x + 30, "left"), ("Kind", r.right - 190, "left"), ("Qty", r.right - 80, "right"),
                                ("Weight", r.right - 6, "right")):
            self.text(label, (x, y), "small", DIM, align)
        y += 18
        if not c.inventory:
            self.text("The pack is empty.", (r.x, y + 4), "body", DIM)
            return
        g.selected_item = min(g.selected_item, len(c.inventory) - 1)
        for i, item in enumerate(c.inventory):
            row = pygame.Rect(r.x, y, r.w, 22)
            self.list_row(row, i == g.selected_item, lambda _pos, i=i: setattr(g, "selected_item", i))
            if item.equipped:
                self.text("E", (r.x + 8, y + 2), "bold", ACCENT)
            self.text(item.name, (r.x + 30, y + 2), "body", TEXT, max_width=r.w - 240)
            self.text(item.kind, (r.right - 190, y + 2), "body", DIM)
            self.text(str(item.qty), (r.right - 80, y + 2), "body", TEXT, "right")
            self.text(f"{item.weight * item.qty:.1f}", (r.right - 6, y + 2), "body", TEXT, "right")
            y += 23
        item = c.inventory[g.selected_item]
        y += 10
        pygame.draw.line(self.screen, BORDER, (r.x, y), (r.right, y))
        y = self.paragraph(item.description or "Nothing special.", r.x, y + 8, r.w)
        verb = ("put away" if item.equipped else "equip") if item.slot else "use"
        self.text(f"Use (U) to {verb} it. E marks worn items.", (r.x, y + 4), "small", DIM)

    def tab_spellbook(self, r: pygame.Rect) -> None:
        g, c = self.game, self.game.character
        self.text(f"{c.name}'s spellbook", (r.x, r.y), "title", ACCENT)
        y = r.y + 32
        if not c.spells:
            self.text(f"A {c.profession.lower()} knows no spells.", (r.x, y), "body", DIM)
            return
        g.selected_spell = min(g.selected_spell, len(c.spells) - 1)
        for realm in REALMS:
            spells = [(i, s) for i, s in enumerate(c.spells) if s.realm == realm]
            if not spells:
                continue
            cur, top = c.spell_points.get(realm, [0, 0])
            pygame.draw.rect(self.screen, C_REALM[realm], (r.x, y + 3, 10, 12))
            self.text(realm, (r.x + 18, y), "bold", TEXT)
            self.bar(pygame.Rect(r.right - 200, y + 4, 120, 10), cur, top, C_REALM[realm])
            self.text(f"{cur} / {top}", (r.right - 6, y), "body", TEXT, "right")
            y += 22
            for i, s in spells:
                row = pygame.Rect(r.x, y, r.w, 22)
                self.list_row(row, i == g.selected_spell, lambda _pos, i=i: setattr(g, "selected_spell", i))
                self.text(s.name, (r.x + 30, y + 2), "body", TEXT if cur >= s.cost else DIM, max_width=r.w - 220)
                self.text(f"level {s.level}", (r.right - 170, y + 2), "body", DIM)
                self.text(f"{s.cost} pts", (r.right - 6, y + 2), "body", TEXT, "right")
                y += 23
            y += 6
        spell = c.spells[g.selected_spell]
        pygame.draw.line(self.screen, BORDER, (r.x, y + 2), (r.right, y + 2))
        y = self.paragraph(spell.description or "No description.", r.x, y + 10, r.w)
        self.text("Cast (C) casts the selected spell.", (r.x, y + 4), "small", DIM)

    def tab_skills(self, r: pygame.Rect) -> None:
        c = self.game.character
        self.text(f"{c.name}'s skills", (r.x, r.y), "title", ACCENT)
        gap = 20
        col = (r.w - gap * (len(SKILL_CATEGORIES) - 1)) // len(SKILL_CATEGORIES)
        for k, cat in enumerate(SKILL_CATEGORIES):
            x, y = r.x + k * (col + gap), r.y + 34
            self.text(cat, (x, y), "bold", ACCENT)
            y += 24
            skills = sorted((s for s in c.skills if s.category == cat), key=lambda s: -s.value)
            if not skills:
                self.text("none", (x, y), "body", DIM)
            for s in skills:
                self.text(s.name, (x, y), "body", TEXT, max_width=col - 34)
                self.text(str(s.value), (x + col, y), "body", TEXT, "right")
                self.bar(pygame.Rect(x, y + 20, col, 6), s.value, 100, C_XP)
                y += 34

    def tab_journal(self, r: pygame.Rect) -> None:
        g = self.game
        tx, ty = g.tile_xy
        t = g.world.tile(tx, ty)
        self.text("Journal", (r.x, r.y), "title", ACCENT)
        self.text(g.clock(), (r.right, r.y + 3), "body", TEXT, "right")
        y = r.y + 32
        rows = (("Place", g.place_name()), ("Biome", nice(t.biome)), ("World tile", f"{tx}, {ty}"),
                ("Position", f"{g.x}, {g.y}"), ("Elevation", f"{t.elevation_m:.0f} m"),
                ("Climate", f"{t.temperature_c:.0f} °C, {t.rainfall_mm:.0f} mm rain"),
                ("Surroundings", f"{t.alignment}, savagery {t.savagery:.0f}, arcane flux {t.arcane_flux:.0f}"),
                ("Monster level", f"{g.danger_level():.1f} here, {float(g.world.fields['wild_level'][ty, tx]):.1f} in the wilds"))
        for label, value in rows:
            self.text(label, (r.x, y), "body", DIM)
            self.text(value, (r.x + 110, y), "body", TEXT, max_width=r.w - 110)
            y += 20
        flora = g.world.flora(tx, ty)
        trees = ", ".join(nice(name) for name, _share in flora.get("tree", [])[:5])
        if trees:
            self.text("Trees", (r.x, y), "body", DIM)
            self.text(trees, (r.x + 110, y), "body", TEXT, max_width=r.w - 110)
            y += 20
        y += 10
        self.text("Creatures in sight", (r.x, y), "bold", ACCENT)
        y += 22
        seen: dict[str, tuple] = {}
        for found in g.creatures_near(30):
            seen.setdefault(found[3].species, found)
        if not seen:
            self.text("none", (r.x, y), "body", DIM)
            y += 20
        for species, (d, dx, dy, c) in list(seen.items())[:5]:
            pygame.draw.circle(self.screen, creature_colour(c), (r.x + 6, y + 9), 5)
            self.text(nice(species), (r.x + 18, y), "body", TEXT, max_width=r.w - 280)
            self.text(f"{nice(c.kind)}, level {c.level}", (r.right - 250, y), "body", DIM, max_width=150)
            self.text(f"{d:.0f} {direction(dx, dy)}" if d >= 1 else "here", (r.right, y), "body", TEXT, "right")
            y += 20
        y += 10
        self.text("Known places nearby", (r.x, y), "bold", ACCENT)
        y += 22
        W = g.cfg.width

        def dist(s) -> float:
            dx = abs(s.x - tx)
            if g.cfg.wrap_x:
                dx = min(dx, W - dx)
            return (dx * dx + (s.y - ty) ** 2) ** 0.5

        for s in sorted(g.world.sites, key=dist)[:4]:
            state = f"ruined in {s.ruined}" if s.ruined is not None else f"founded {s.founded}"
            self.text(s.name, (r.x, y), "body", TEXT, max_width=r.w - 260)
            self.text(f"{nice(s.kind)}, {state}", (r.right - 250, y), "body", DIM, max_width=170)
            self.text(f"{dist(s):.0f} tiles", (r.right, y), "body", TEXT, "right")
            y += 20

    # -------------------------------------------------------------- log ----
    def draw_log(self, rect: pygame.Rect) -> None:
        self.panel(rect)
        self.text("Log", (rect.x + 10, rect.y + 6), "bold", ACCENT)
        lh = self.fonts["body"].get_linesize()
        body = pygame.Rect(rect.x + 10, rect.y + 28, rect.w - 20, rect.h - 34)
        lines: list[tuple[str, bool]] = []
        for k, entry in enumerate(self.game.log[-60:]):
            fresh = k >= len(self.game.log[-60:]) - 1
            lines += [(line, fresh) for line in self.wrap(entry, body.w)]
        visible = max(1, body.h // lh)
        self.log_scroll = max(0, min(self.log_scroll, len(lines) - visible))
        end = len(lines) - self.log_scroll
        y = body.y
        for line, fresh in lines[max(0, end - visible):end]:
            self.text(line, (body.x, y), "body", TEXT if fresh else DIM)
            y += lh
        self.hits.append((rect, lambda _pos: None))

    # ---------------------------------------------------------- actions ----
    def draw_actions(self, rect: pygame.Rect) -> None:
        g = self.game
        if g.battle is not None:
            self.draw_orders(rect)
            return
        self.panel(rect)
        pad = 10
        inner = rect.inflate(-pad * 2, -pad * 2)
        cell = min(44, (inner.h - 8) // 3)
        pad_w = cell * 3 + 8
        for i, (label, dx, dy) in enumerate(_PAD):                      # movement pad
            b = pygame.Rect(inner.x + (i % 3) * (cell + 4), inner.y + (i // 3) * (cell + 4), cell, cell)
            if label:
                self.button(b, label, lambda _pos, dx=dx, dy=dy: g.move(dx, dy), dim=g.mode != "local")
            else:
                pygame.draw.circle(self.screen, ACCENT, b.center, 5)
        x0 = inner.x + pad_w + 14
        zoom_w = 44
        grid_w = inner.right - x0 - zoom_w - 8
        cols = 5
        rows = (len(self.actions) + cols - 1) // cols
        bw, bh = (grid_w - 6 * (cols - 1)) // cols, min(56, (inner.h - 6 * (rows - 1)) // rows)
        for i, a in enumerate(self.actions):
            b = pygame.Rect(x0 + (i % cols) * (bw + 6), inner.y + (i // cols) * (bh + 6), bw, bh)
            label = "Local" if a.id == "map" and g.mode == "world" else a.label
            dim = (a.id == "travel") != (g.mode == "world") and a.id in ("travel", "look", "search", "gather")
            self.button(b, label, lambda _pos, a=a: self.run_action(a), hint=a.hotkey.upper(), dim=dim)
        zx = inner.right - zoom_w
        self.button(pygame.Rect(zx, inner.y, zoom_w, bh), "+", lambda _pos: self.local.change_zoom(1), hint="zoom")
        self.button(pygame.Rect(zx, inner.y + bh + 6, zoom_w, bh), "−", lambda _pos: self.local.change_zoom(-1), hint="zoom")
        y = inner.y + rows * (bh + 6) + 2
        if y + 16 <= inner.bottom:
            self.text("Arrows/WASD move · 1-6 character · Tab sheet · click map to look",
                      (x0, y), "small", DIM, max_width=inner.right - x0)

    def run_action(self, action: Action) -> None:
        action.run(self.game)
        self.log_scroll = 0

    # ------------------------------------------------------------ input ----
    def click(self, pos) -> None:
        for rect, on_click in reversed(self.hits):
            if rect.collidepoint(pos):
                on_click(pos)
                return

    def handle(self, event: pygame.event.Event) -> None:
        g = self.game
        if event.type == pygame.QUIT:
            self.running = False
        elif event.type == pygame.VIDEORESIZE:
            w, h = max(event.w, MIN_SIZE[0]), max(event.h, MIN_SIZE[1])
            if (w, h) != (event.w, event.h):
                self.screen = pygame.display.set_mode((w, h), pygame.RESIZABLE)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self.click(event.pos)
        elif event.type == pygame.MOUSEWHEEL:
            pos = pygame.mouse.get_pos()
            if self.rects["log"].collidepoint(pos):
                self.log_scroll += event.y * 2
            elif self.rects["map"].collidepoint(pos) and g.mode == "local":
                self.local.change_zoom(1 if event.y > 0 else -1)
        elif event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self.running = False
            elif g.battle is not None:
                self.battle_key(event)
            elif event.key in _MOVES:
                g.move(*_MOVES[event.key])
                self.log_scroll = 0
            elif event.key == pygame.K_TAB:
                step = -1 if event.mod & pygame.KMOD_SHIFT else 1
                self.tab = (self.tab + step) % len(TABS)
            elif pygame.K_1 <= event.key <= pygame.K_9:
                self.select_character(event.key - pygame.K_1)
            elif event.key in (pygame.K_PLUS, pygame.K_EQUALS, pygame.K_KP_PLUS):
                self.local.change_zoom(1)
            elif event.key in (pygame.K_MINUS, pygame.K_KP_MINUS):
                self.local.change_zoom(-1)
            else:
                name = pygame.key.name(event.key)
                for a in self.actions:
                    if a.hotkey == name:
                        self.run_action(a)
                        break

    def battle_key(self, event: pygame.event.Event) -> None:
        g, b = self.game, self.game.battle
        keys = {pygame.K_f: combat.FIGHT, pygame.K_p: combat.PARRY, pygame.K_s: combat.SPELL, pygame.K_u: combat.USE,
                pygame.K_r: combat.RUN}
        if event.key == pygame.K_TAB:
            self.tab = (self.tab + (-1 if event.mod & pygame.KMOD_SHIFT else 1)) % len(TABS)
        elif b.state != combat.ONGOING:
            if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                g.end_battle()
        elif event.key == pygame.K_BACKSPACE:
            self.battle_back()
        elif b.pending is not None:
            if pygame.K_1 <= event.key <= pygame.K_9:
                self.battle_target(event.key - pygame.K_1)
        elif event.key in keys:
            self.battle_order(keys[event.key])

    def run(self) -> None:
        clock = pygame.time.Clock()
        while self.running:
            for event in pygame.event.get():
                self.handle(event)
            self.draw()
            pygame.display.flip()
            clock.tick(30)
        pygame.quit()

    def screenshot(self, path: str) -> None:
        self.draw()
        pygame.image.save(self.screen, path)
