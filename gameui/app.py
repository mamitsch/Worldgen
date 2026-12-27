"""The window: map on the left half, party sheets in tabs on the right, log and action panel below."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

import pygame

from .game import Action, Game, default_actions, delve_actions, direction, nice, road_actions
from . import art, combat, craftview, fateview, ink, save
from .crawl import CrawlView
from .iso import IsoMap
from .look import C
from .mapview import BattleView, DelveView, LocalMap, WorldMap, creature_colour
from worldgen import generate_world, rpg
from worldgen.data.aspects import BY_ASPECT
from worldgen.data.factions import FACTION_BY_KEY, FACTIONS, ORGANIZATION, RANKS, SECT
from worldgen.data.lore import PEOPLES, called, folk
from worldgen.data.relations import quarter_name
from worldgen.play.reputation import name_of as people_name, people_of
from worldgen.play.standing import word as standing_word
from worldgen.stages.danger import LEVELS
from worldgen.words import a, count

from .creation import ALLOCATABLE, PARTY_SIZE
from .party import ATTRIBUTE_NAMES, ATTRIBUTES, EQUIP_SLOTS, GROUPS, REALMS, SKILL_CATEGORIES, group_of

SORT_NAMES = {"herb": "Herbs", "ore": "Ore", "part": "Monster parts"}       # what the special bags hold
KIND_WORDS = {"potion": "pill", "scroll": "talisman", "bag": "pouch"}            # kinds of things whose name is older than the world
SHORT_CLASS = {"Talisman Master": "Talisman", "Daoist Priest": "Daoist", "Shadow Hand": "Shadow", "Pill Alchemist": "Pills", "Qin Player": "Qin",
               "Soul Cultivator": "Soul", "Heavenly Guard": "Guard", "Celestial Master": "Master",
               "Sword Cultivator": "Sword", "Shadow Assassin": "Assassin"}      # on the narrow cards of the party
TABS = ("Character", "Inventory", "Spellbook", "Skills", "Journal", "Quests", "Reputation")
ROW_H = 23                                       # of the lists in the sheet
DETAIL = 3                                       # lines kept free below them for the words on the picked row, so that the list never jumps
MIN_SIZE = (960, 600)

_MOVES = {pygame.K_UP: (0, -1), pygame.K_DOWN: (0, 1), pygame.K_LEFT: (-1, 0), pygame.K_RIGHT: (1, 0),
          pygame.K_w: (0, -1), pygame.K_s: (0, 1), pygame.K_a: (-1, 0), pygame.K_d: (1, 0),
          pygame.K_KP8: (0, -1), pygame.K_KP2: (0, 1), pygame.K_KP4: (-1, 0), pygame.K_KP6: (1, 0),
          pygame.K_KP7: (-1, -1), pygame.K_KP9: (1, -1), pygame.K_KP1: (-1, 1), pygame.K_KP3: (1, 1)}
_PAD = (("NW", -1, -1), ("N", 0, -1), ("NE", 1, -1), ("W", -1, 0), ("", 0, 0), ("E", 1, 0),
        ("SW", -1, 1), ("S", 0, 1), ("SE", 1, 1))
_PAD_NAME = {(dx, dy): name for name, dx, dy in _PAD}


def draw_walk(screen: pygame.Surface, box: pygame.Rect, dx: int, dy: int, colour: tuple) -> None:
    """The sign of a movement button in the first-person view: a straight arrow to walk, a bent one to turn. The
    corners step aside."""
    c, r = pygame.Vector2(box.center), box.w * 0.26
    if dy == 0:                                           # turn: up, then to the side
        points = [c + (-dx * r * 0.7, r), c + (-dx * r * 0.7, -r * 0.35), c + (dx * r * 0.3, -r * 0.35)]
        pygame.draw.lines(screen, colour, False, points, 4)
        tip = c + (dx * r * 0.2, -r * 0.35)
        way = pygame.Vector2(dx, 0)
    else:
        way = pygame.Vector2(dx, 0) if dx else pygame.Vector2(0, dy)
        pygame.draw.line(screen, colour, c - way * r, c + way * r * 0.2, 4)
        tip = c + way * r * 0.1
        if dx:                                            # a wall beside the way tells it from a turn
            pygame.draw.line(screen, colour, c + way * r * 1.25 + (0, -r), c + way * r * 1.25 + (0, r), 2)
    across = pygame.Vector2(-way.y, way.x)
    pygame.draw.polygon(screen, colour, [tip + way * r * 0.9, tip + across * r * 0.6, tip - across * r * 0.6])


def layout(width: int, height: int) -> dict[str, pygame.Rect]:
    """Screen regions: the map takes the left half, the bottom strip holds log and actions."""
    bottom = max(176, int(height * 0.25))
    top = height - bottom
    half = width // 2
    return {"map": pygame.Rect(0, 0, half, top), "sheet": pygame.Rect(half, 0, width - half, top),
            "log": pygame.Rect(0, top, half, bottom), "actions": pygame.Rect(half, top, width - half, bottom)}


@dataclass
class Dialog:
    """A question over the whole window. ``choices``: (label, key, what to do); the last one is the way out by Esc."""
    title: str
    text: str
    choices: list
    rows: list = field(default_factory=list)      # things to pick from, by number key: (label, what to do)
    must: bool = False                            # Esc does not get around it


class App:
    def __init__(self, game: Game, size: tuple[int, int] = (1280, 800), actions: list[Action] | None = None):
        pygame.init()
        pygame.display.set_caption("Worldgen")
        self.screen = pygame.display.set_mode(size, pygame.RESIZABLE)
        pygame.key.set_repeat(220, 55)
        self.game = game
        self.actions = actions if actions is not None else default_actions()
        self.tab = 0
        self.retro = save.settings().get("retro", True)   # pictures instead of plain shapes
        self.angled = save.settings().get("angled", False)        # the land at an angle instead of from above
        self.ink = save.settings().get("look", "ink") == "ink"      # everything as an ink painting on paper, or as pixel art
        self._choose_look()
        self.flat, self.iso = LocalMap(game, retro=self.retro), IsoMap(game)
        self.worldmap = WorldMap(game, self.retro)
        self.battleview = BattleView(game, self.retro)
        self.first_person = save.settings().get("first_person", True)      # a dungeon through the party's eyes or its plan
        self.delveview, self.crawl = DelveView(game, self.retro), CrawlView(game, save.settings().get("small_plan", True))
        self.log_scroll = 0
        self.sheet_scroll = 0                             # rows scrolled past in the pack or the spellbook
        self._sheet_seen: tuple = ()                      # the choice that list was last drawn for
        self.rep_scroll = 0                               # lines scrolled past in the list of standings
        self.quest_scroll = 0                             # quests scrolled past in the quest log
        self.dialog: Dialog | None = None                 # a question that has to be answered first
        self.running = True
        self._first: Game | None = None                   # the game that ``first_save`` has dealt with
        self._load_error = ""
        game.on_wait = self.draw_wait
        self.hits: list[tuple[pygame.Rect, object]] = []
        names = "dejavusans,verdana,arial,helvetica"
        self.fonts = {"small": pygame.font.SysFont(names, 13), "body": pygame.font.SysFont(names, 15),
                      "bold": pygame.font.SysFont(names, 15, bold=True), "title": pygame.font.SysFont(names, 19, bold=True)}
        self.rects = layout(*self.screen.get_size())

    # ---------------------------------------------------------- drawing ----
    def text(self, s: str, pos, font: str = "body", colour=None, align: str = "left", max_width: int | None = None) -> int:
        f = self.fonts[font]
        if max_width is not None:
            while s and f.size(s)[0] > max_width:
                s = s[:-2].rstrip() + "…" if len(s) > 2 else ""
        img = f.render(s, True, colour or C.TEXT)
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

    def paragraph(self, s: str, x: int, y: int, width: int, font: str = "body", colour=None) -> int:
        for line in self.wrap(s, width, font):
            self.text(line, (x, y), font, colour)
            y += self.fonts[font].get_linesize()
        return y

    def panel(self, rect: pygame.Rect) -> None:
        pygame.draw.rect(self.screen, C.PANEL, rect)
        if C.ink:
            ink.frame(self.screen, rect, C.FRAME, 2.0)
        else:
            pygame.draw.rect(self.screen, C.BORDER, rect, 1)

    def bar(self, rect: pygame.Rect, value: float, maximum: float, colour) -> None:
        pygame.draw.rect(self.screen, C.WELL, rect)
        if maximum > 0 and value > 0:
            pygame.draw.rect(self.screen, colour, (rect.x, rect.y, max(1, int(rect.w * min(1.0, value / maximum))), rect.h))
        pygame.draw.rect(self.screen, C.BORDER, rect, 1)

    def button(self, rect: pygame.Rect, label: str, on_click, hint: str = "", active: bool = False, dim: bool = False) -> None:
        hover = rect.collidepoint(pygame.mouse.get_pos())
        pygame.draw.rect(self.screen, C.PANEL_HI if (hover or active) else C.PANEL, rect, border_radius=4)
        if C.ink:
            ink.frame(self.screen, rect, C.FRAME if active or not dim else C.FAINT, 2.2 if active else 1.3)
        else:
            pygame.draw.rect(self.screen, C.ACCENT if active else C.BORDER, rect, 1, border_radius=4)
        colour = C.DIM if dim else C.TEXT
        if hint:
            fits = self.fonts["bold"].size(label)[0] <= rect.w - 6
            self.text(label, (rect.centerx, rect.centery - (16 if fits else 14)), "bold" if fits else "small", colour, "center", rect.w - 4)
            self.text(hint, (rect.centerx, rect.centery + 2), "small", C.DIM, "center")
        else:
            h = self.fonts["bold"].get_height()
            self.text(label, (rect.centerx, rect.centery - h // 2), "bold", colour, "center", rect.w - 6)
        self.hits.append((rect, on_click))

    def draw(self) -> None:
        self.rects = layout(*self.screen.get_size())
        self.hits = []
        self.game.refresh()
        C.fight(self.game.battle is not None)
        if self.game.over and self.game.battle is None and self.dialog is None:
            self.ask_fallen()
        self.screen.fill(C.BG)
        self.draw_map(self.rects["map"])
        self.draw_sheet(self.rects["sheet"])
        self.draw_log(self.rects["log"])
        self.draw_actions(self.rects["actions"])
        if self.dialog is not None:
            self.draw_dialog()
        if art.INK:
            ink.lay_paper(self.screen)

    def draw_wait(self, text: str) -> None:
        """Say why the picture stands still, before a calculation that takes a second or more."""
        area = self.map_area()
        box = pygame.Rect(0, 0, min(340, area.w - 20), 44)
        box.center = area.center
        pygame.draw.rect(self.screen, C.PANEL, box, border_radius=6)
        pygame.draw.rect(self.screen, C.ACCENT, box, 2, border_radius=6)
        self.text(text, (box.centerx, box.y + 13), "body", C.TEXT, "center", max_width=box.w - 20)
        if art.INK:
            ink.lay_paper(self.screen, box)
        pygame.display.flip()

    # ------------------------------------------------- saving, questions ----
    def ask(self, title: str, text: str, choices: list, rows: list = ()) -> None:
        self.dialog = Dialog(title, text, choices, list(rows))

    def answer(self, run) -> None:
        self.dialog = None
        if run is not None:
            run()

    def draw_dialog(self) -> None:
        d = self.dialog
        w, h = self.screen.get_size()
        shade = pygame.Surface((w, h), pygame.SRCALPHA)
        shade.fill((255, 255, 255, 190) if C.ink else (0, 0, 0, 150))
        self.screen.blit(shade, (0, 0))
        box = pygame.Rect(0, 0, 680 if d.rows else 520, 180 + 34 * len(d.rows))
        box.center = (w // 2, h // 2)
        pygame.draw.rect(self.screen, C.PANEL, box, border_radius=6)
        pygame.draw.rect(self.screen, C.ACCENT, box, 2, border_radius=6)
        self.text(d.title, (box.x + 20, box.y + 16), "title", C.ACCENT, max_width=box.w - 40)
        self.paragraph(d.text, box.x + 20, box.y + 48, box.w - 40)
        self.hits = []                                    # nothing behind the question can be clicked
        for k, (label, run) in enumerate(d.rows):
            row = pygame.Rect(box.x + 20, box.y + 96 + 34 * k, box.w - 40, 30)
            self.list_row(row, False, lambda _pos, run=run: self.answer(run))
            self.text(f"{k + 1}  {label}", (row.x + 8, row.y + 6), "body", C.TEXT, max_width=row.w - 16)
        n = len(d.choices)
        bw = (box.w - 40 - 8 * (n - 1)) // n
        for k, (label, key, run) in enumerate(d.choices):
            self.button(pygame.Rect(box.x + 20 + k * (bw + 8), box.bottom - 66, bw, 48), label,
                        lambda _pos, run=run: self.answer(run), hint="ENTER" if key == pygame.K_RETURN else pygame.key.name(key).upper())

    def dialog_key(self, event: pygame.event.Event) -> None:
        d = self.dialog
        key = pygame.K_RETURN if event.key == pygame.K_KP_ENTER else event.key
        for _label, k, run in d.choices:
            if key == k:
                self.answer(run)
                return
        if 0 <= key - pygame.K_1 < len(d.rows):
            self.answer(d.rows[key - pygame.K_1][1])
        elif key == pygame.K_ESCAPE and not d.must:
            self.answer(d.choices[-1][2])

    def quit(self) -> None:
        self.running = False

    def ask_quit(self) -> None:
        """Esc on the map, or the window's close button."""
        g = self.game
        stay = ("Keep playing", pygame.K_ESCAPE, None)
        if g.can_pause:
            self.ask("Leave the game?", "The game keeps this exact place and goes on from here, once." + (
                " The party leaves the road." if g.journey is not None else ""),
                     [("Pause and quit", pygame.K_RETURN, self.pause_and_quit), ("Quit, no save", pygame.K_q, self.quit), stay])
        else:
            self.ask("Leave the game?", "A fight cannot be paused. The game will go on from the last save." if g.battle is not None
                     else "There is nothing to save yet: the party has not set out.", [("Quit", pygame.K_q, self.quit), stay])

    def write_save(self, game: Game | None = None) -> bool:
        """Save without asking whether the rules allow it here; see ``save_here`` for the player's own wish."""
        g = game or self.game
        try:
            save.save(g)
        except save.SaveError as err:
            g.say(str(err))
            return False
        g.say("Game saved.")
        return True

    def save_here(self) -> bool:
        """The player wants to save: only at an array stone."""
        if self.game.can_save:
            return self.write_save()
        self.game.say("The game can only be saved at an array stone.")
        return False

    def first_save(self) -> None:
        """A new party gets a save where it sets out, so that even an early defeat has something to go back to."""
        if not self.game.has_save and self.game.settled and self._first is not self.game:
            self._first = self.game                       # tried once: a full disk must not be asked in every frame
            self.write_save()

    def pause_and_quit(self) -> None:
        """Leave the game; it goes on from this very spot, once."""
        try:
            save.pause(self.game)
        except save.SaveError as err:
            self.game.say(str(err))
            return
        self.quit()

    def save_rows(self) -> list:
        return [(f"{'Paused, ' if r['paused'] else ''}{r['label']}: {', '.join(r['party'])}, level {r['level']}", lambda p=r["path"]: self.load_save(p))
                for r in save.listing(self.game.world)]

    def ask_load(self) -> None:
        rows = self.save_rows()
        if not rows:
            self.game.say("There is no saved game of this world yet.")
            return
        self.ask("Load a saved game?", "What happened since the last save is lost. Enter takes the newest. A paused game can be resumed only once.",
                 [("Newest", pygame.K_RETURN, rows[0][1]), ("Cancel", pygame.K_ESCAPE, None)], rows)

    def offer_save(self) -> None:
        """At the start: go on with a saved game of this world, or begin with a new party."""
        rows = self.save_rows()
        if rows:
            self.ask("Welcome back", "Enter goes on with the newest game. A paused game can be resumed only once. A new party leaves the others as they are.",
                     [("Continue", pygame.K_RETURN, rows[0][1]), ("New party", pygame.K_n, None)], rows)

    def ask_fallen(self) -> None:
        """The game is over. There is no way around this question."""
        g, rows = self.game, self.save_rows()
        text = f"{g.fallen or g.clock.label()}. {self._load_error}".strip()
        choices = [("New party", pygame.K_n, self.new_party), ("Quit", pygame.K_q, self.quit)]
        if rows:
            choices.insert(0, ("Load newest", pygame.K_RETURN, rows[0][1]))
        self.ask("The party has fallen", text, choices, rows)
        self.dialog.must = True

    def new_party(self) -> None:
        self.draw_wait("A new story begins ...")
        self.set_game(Game(self.game.world, create=True))

    def load_save(self, path=None, look_only: bool = False) -> bool:
        """Go on with a save: the given one, or the newest of this world. This uses up the pause of that party,
        unless the game is only looked at."""
        path = path or next(iter(save.files(self.game.cfg)), None)
        try:
            if path is None:
                raise save.SaveError("There is no saved game of this world yet.")
            data, world = save.read(path), self.game.world
            if save.config_of(data) != world.config:      # made before the danger zones: it keeps the land it had
                self.draw_wait("The world of the save takes shape ...")
                world = generate_world(save.config_of(data))
            game = save.restore(data, world)
            if not look_only:
                save.resumed(game)
        except save.SaveError as err:
            self._load_error = str(err)
            self.game.say(str(err))
            return False
        self.set_game(game)
        game.say("Game loaded.")
        return True

    def set_game(self, game: Game) -> None:
        self.game = game
        game.on_wait = self.draw_wait
        self.flat, self.iso = LocalMap(game, self.flat.zoom, self.retro), IsoMap(game, self.iso.width, self.iso.turn)
        self.worldmap = WorldMap(game, self.retro)
        self.battleview, self.delveview = BattleView(game, self.retro), DelveView(game, self.retro)
        self.crawl = CrawlView(game, self.crawl.show_plan)
        self.log_scroll = 0
        self._load_error = ""

    @property
    def local(self) -> LocalMap | IsoMap:
        """The view of the land in use. The angled one needs the pictures of the retro look."""
        return self.iso if self.angled and self.retro else self.flat

    def toggle_angle(self) -> None:
        """Switch between the land from above and at an angle."""
        self.angled = self.local is self.flat
        if self.angled and not self.retro:
            self.toggle_retro()
        save.keep_setting("angled", self.angled)

    @property
    def crawling(self) -> bool:
        """Whether the dungeon is seen through the eyes of the party. This view needs the pictures of the retro look."""
        return self.first_person and self.retro and self.game.delve is not None

    def toggle_eyes(self) -> None:
        """Switch between the view from the party's eyes and the plan of the floor."""
        self.first_person = not (self.first_person and self.retro)
        if self.first_person and not self.retro:
            self.toggle_retro()
        save.keep_setting("first_person", self.first_person)

    def step(self, right: int, down: int) -> None:
        """Move towards a direction of the screen."""
        g = self.game
        if self.crawling:                                 # left and right turn, the upper corners step aside
            if down == 0:
                self.crawl.turn(right)
            elif right:
                self.crawl.step(0, right)
            else:
                self.crawl.step(-down)
            return
        if g.mode == "world" and g.delve is None and not g.busy:
            self.worldmap.pan(right, down)
            return
        if self.local is self.iso and g.mode == "local" and g.delve is None:
            right, down = self.iso.steer(right, down)
        g.move(right, down)

    def toggle_retro(self) -> None:
        """Between the pictures and the plain shapes of the first version. The choice is kept for the next start."""
        self.retro = not self.retro
        self.flat.set_retro(self.retro)
        self.worldmap.retro = self.battleview.retro = self.delveview.retro = self.retro
        save.keep_setting("retro", self.retro)
        if self.ink:
            self._new_pictures()

    def toggle_ink(self) -> None:
        """Between the pixel art and the same pictures as an ink painting. This look needs the pictures."""
        self.ink = not (self.ink and self.retro)
        if self.ink and not self.retro:
            self.toggle_retro()
        save.keep_setting("look", "ink" if self.ink else "pixels")
        self._new_pictures()

    def _choose_look(self) -> None:
        art.set_ink(self.ink and self.retro)
        C.use(self.ink and self.retro)

    def _new_pictures(self) -> None:
        """Throw away what was painted in the other look."""
        self._choose_look()
        game = self.game
        self.flat, self.iso = LocalMap(game, self.flat.zoom, self.retro), IsoMap(game, self.iso.width, self.iso.turn)
        self.worldmap, danger = WorldMap(game, self.retro), self.worldmap.danger
        self.worldmap.danger = danger
        self.battleview, self.delveview = BattleView(game, self.retro), DelveView(game, self.retro)

    def icon(self, image: pygame.Surface | None, x: int, y: int) -> None:
        if image is not None:
            self.screen.blit(image, (x, y))

    # -------------------------------------------------------------- map ----
    def map_area(self) -> pygame.Rect:
        r = self.rects["map"]
        return pygame.Rect(r.x + 1, r.y + 30, r.w - 2, r.h - 31)

    def draw_map(self, rect: pygame.Rect) -> None:
        g = self.game
        self.panel(rect)
        area = self.map_area()
        if g.creation is not None:
            self.draw_creation(rect, area)
            return
        if g.levelup is not None:
            self.draw_levelup(rect, area)
            return
        if g.battle is not None:
            self.draw_battle(rect, area)
            return
        if g.workshop is not None:
            craftview.draw(self, rect, area)
            return
        if g.town is not None:
            self.draw_town(rect, area)
            return
        if g.stone is not None:
            self.text(g.clock_label(), (rect.right - 10, rect.y + 6), "body", C.DIM, "right")
            self.text(g.place_name(), (rect.x + 10, rect.y + 5), "bold", C.ACCENT, max_width=rect.w - 200)
            self.draw_stone(g.stone, pygame.Rect(area.x + 12, area.y + 10, area.w - 24, area.h - 20))
            return
        if g.delve is not None:
            v = g.delve.view()
            if self.crawling:
                self.crawl.draw(self.screen, area)
                self.hits.append((area, lambda pos: self.crawl.click(pos, area)))
            else:
                self.delveview.draw(self.screen, area)
                self.hits.append((area, lambda pos: g.delve_walk(*self.delveview.tile_at(pos))))
            clock_w = self.text(g.clock_label(), (rect.right - 10, rect.y + 6), "body", C.DIM, "right")
            used = self.text(v["dungeon"], (rect.x + 10, rect.y + 5), "bold", C.ACCENT, max_width=rect.w - clock_w - 200)
            self.text(f"floor {v['depth']} of {v['floors']}, level {v['tier']}{', magic light smothered' if v['smothered'] else ''}", (rect.x + 22 + used, rect.y + 6), "body", C.DIM,
                      max_width=max(0, rect.w - clock_w - used - 50))
            sign = v["stair_sign"]
            if sign is not None:
                self.map_note(area, sign["text"] + (" Its boss is still alive." if sign["boss"] else ""), sign["ready"])
            return
        if g.mode == "local":
            self.local.draw(self.screen, area)
            if art.INK:
                ink.run_out(self.screen, area)
            where = g.place_name()
            biome = g.biome_name()
        else:
            top, low = 44, 24 + 3 * self.fonts["body"].get_linesize()      # room for the legend and the note
            self.screen.fill(C.VOID, area)
            self.worldmap.draw(self.screen, pygame.Rect(area.x, area.y + top, area.w, area.h - top - low))
            self.draw_legend(area)
            tile = g.world_cursor or g.tile_xy
            where = "World map: " + g.place_name(tile)
            biome = g.biome_name(tile)
        clock_w = self.text(g.clock_label(), (rect.right - 10, rect.y + 6), "body", C.DIM, "right")
        used = self.text(where, (rect.x + 10, rect.y + 5), "bold", C.ACCENT, max_width=rect.w - clock_w - 40)
        if self.fonts["body"].size(biome)[0] <= rect.w - clock_w - used - 40:
            self.text(biome, (rect.x + 22 + used, rect.y + 6), "body", C.DIM)
        self.hits.append((area, self.click_map))
        if g.mode == "world":
            self.button(pygame.Rect(area.x + 8, area.y + 8, 112, 26), "Land (O)" if self.worldmap.danger else "Danger (O)",
                        lambda _pos: self.toggle_zones())
        if g.mode == "local":
            sign, stone = g.entrance_sign(), g.stone_here()
            note = sign and (sign["text"], sign["ready"])
            if stone is not None:
                note = f"{stone.name}. Enter (E): save the game or travel to another stone.", True
        else:
            note = g.route_note() if not g.choosing else None
            if g.world_cursor is not None and g.journey is None:
                zone = g.zone_note(g.world_cursor)
                note = (f"{zone[0]} {note[0]}", zone[1] and note[1]) if note is not None else zone
        if note is not None:
            self.map_note(area, *note)

    def change_zoom(self, step: int) -> None:
        (self.worldmap if self.game.mode == "world" else self.local).change_zoom(step)

    def toggle_zones(self) -> None:
        self.worldmap.danger = not self.worldmap.danger

    def draw_legend(self, area: pygame.Rect) -> None:
        """The nine danger tiers with the monster level of their land."""
        if not self.worldmap.danger:
            return
        w = min(34, (area.w - 210) // 9)
        x, y = area.right - 9 * w - 8, area.y + 8
        box = pygame.Rect(x - 66, y - 3, 9 * w + 70, 36)
        pygame.draw.rect(self.screen, C.PANEL, box, border_radius=4)
        self.text("Danger", (x - 60, y - 1), "small", C.TEXT)
        self.text("level", (x - 60, y + 15), "small", C.DIM)
        for k, colour in enumerate(C.TIERS):
            cell = pygame.Rect(x + k * w, y, w - 1, 15)
            self.screen.fill(colour, cell)
            self.text(str(k + 1), (cell.centerx, cell.y - 1), "small", (20, 16, 12) if k < (8 if C.ink else 5) else (250, 244, 226), "center")
            self.text(f"{LEVELS[k]:.0f}", (cell.centerx, y + 15), "small", C.DIM, "center")

    def map_note(self, area: pygame.Rect, words: str, fine: bool) -> None:
        """Text along the lower edge of the map, red when it is a warning."""
        lines = self.wrap(words, area.w - 32, "body")
        step = self.fonts["body"].get_linesize()
        strip = pygame.Rect(area.x + 8, area.bottom - 16 - step * len(lines), area.w - 16, 8 + step * len(lines))
        pygame.draw.rect(self.screen, C.PANEL, strip, border_radius=4)
        pygame.draw.rect(self.screen, C.ACCENT if fine else C.HP, strip, 1, border_radius=4)
        for k, line in enumerate(lines):
            self.text(line, (strip.centerx, strip.y + 4 + k * step), "body", C.TEXT if fine else C.WARN, "center")

    def draw_battle(self, rect: pygame.Rect, area: pygame.Rect) -> None:
        g, b = self.game, self.game.battle
        live = b.groups
        asking = b.pending is not None and b.pending.ask == "group"
        self.battleview.draw(self.screen, area, highlight=asking, floor=area.bottom - 14 - 22 * len(live))
        if art.INK:
            ink.run_out(self.screen, area)
        clock_w = self.text(g.clock_label(), (rect.right - 10, rect.y + 6), "body", C.DIM, "right")
        title = {combat.ONGOING: f"Combat, round {b.round + 1}", combat.WON: "Victory",
                 combat.LOST: "Defeat", combat.FLED: "Escaped"}[b.state]
        used = self.text(title, (rect.x + 10, rect.y + 5), "bold", C.BLOOD)
        self.text(g.delve.dungeon.name if g.delve is not None else g.place_name(), (rect.x + 22 + used, rect.y + 6), "body", C.DIM,
                  max_width=rect.w - clock_w - used - 50)
        y = area.bottom - 8 - 22 * len(live)                 # the groups by number, as on the Wizardry screen
        if live:
            strip = pygame.Surface((area.w, 22 * len(live) + 12), pygame.SRCALPHA)
            strip.fill((255, 255, 255, 205) if C.ink else (14, 12, 10, 190))
            self.screen.blit(strip, (area.x, y - 6))
        for n, grp in enumerate(live):
            row = pygame.Rect(area.x + 6, y, area.w - 12, 21)
            can = asking and grp.index in b.pending.groups
            if can:
                self.list_row(row, False, lambda _pos, i=grp.index: self.battle_do(b.target(i)))
            self.text(f"{n + 1}", (row.x + 6, y + 2), "bold", C.ACCENT)
            self.text(grp.name, (row.x + 28, y + 2), "bold", C.TEXT if can or not asking else C.DIM, max_width=row.w - 260)
            weak = BY_ASPECT[grp.aspect].weakness if grp.aspect else ""
            self.text(f"{f'weak to {weak}' if weak else nice(grp.kind)}, level {grp.level}", (row.right - 6, y + 2), "body", C.DIM, "right")
            y += 22
        if asking:
            for box, i in self.battleview.group_rects:
                if i in b.pending.groups:
                    self.hits.append((box, lambda _pos, i=i: self.battle_do(b.target(i))))
        if b.state != combat.ONGOING:
            banner = pygame.Rect(0, 0, 300, 54)
            banner.center = (area.centerx, area.y + area.h // 3)
            pygame.draw.rect(self.screen, C.PANEL, banner, border_radius=6)
            pygame.draw.rect(self.screen, C.BLOOD, banner, 2, border_radius=6)
            self.text(title, (banner.centerx, banner.y + 16), "title", C.BLOOD, "center")

    def battle_do(self, events: list[str]) -> None:
        self.game.battle_events(events)
        self.log_scroll = 0

    def battle_order(self, verb: str) -> None:
        g = self.game
        c = g.character
        spell = c.spells[min(g.selected_spell, len(c.spells) - 1)].key if c.spells else ""
        item = c.inventory[min(g.selected_item, len(c.inventory) - 1)].key if c.inventory else ""
        if verb == combat.SPELL:
            self.tab = TABS.index("Spellbook")
        elif verb == combat.USE:
            self.tab = TABS.index("Inventory")
        self.battle_do(g.battle.choose(verb, spell=spell, item=item))



    def battle_back(self) -> None:
        self.game.battle.back()
        self.game.battle_events([])

    def draw_orders(self, rect: pygame.Rect) -> None:
        """The action panel during a fight: the orders of the character whose turn it is."""
        g, b = self.game, self.game.battle
        self.panel(rect)
        inner = rect.inflate(-20, -20)
        if b.state != combat.ONGOING:
            self.text({combat.WON: "The fight is won.", combat.LOST: "The party was beaten.",
                       combat.FLED: "The party got away."}[b.state], (inner.x, inner.y), "title", C.ACCENT)
            self.button(pygame.Rect(inner.x, inner.y + 36, 180, 48), "Continue", lambda _pos: g.end_battle(), hint="ENTER")
            spoils = b.spoils()
            for k, line in enumerate(spoils[:6]):
                self.text(line, (inner.x + 200, inner.y + 34 + k * 18), "body" if k else "bold", C.TEXT if k else C.ACCENT,
                          max_width=inner.w - 200)
            if len(spoils) > 6:
                self.text(f"and {len(spoils) - 6} more, see the log.", (inner.x + 200, inner.y + 34 + 108), "small", C.DIM)
            return
        i = b.current
        if i is None:
            return
        c = g.party[i]
        self.text(f"{c.name}'s orders", (inner.x, inner.y), "title", C.ACCENT)
        self.text(f"{c.race} {c.profession}, {c.hp} / {c.hp_max} hit points", (inner.right, inner.y + 3), "body", C.DIM, "right")
        y = inner.y + 32
        back = pygame.Rect(inner.right - 92, y + 30, 92, 48)
        p = b.pending
        if p is not None:
            self.button(back, "Back", lambda _pos: self.battle_back(), hint="BKSP")
            room = inner.w - 104
            if p.ask == "power":
                self.text(f"{p.label}: how much power? Each level costs {p.spell.cost} {p.spell.realm} points.",
                          (inner.x, y + 2), "body", C.TEXT, max_width=inner.w)
                for n in range(1, p.max_power + 1):
                    self.button(pygame.Rect(inner.x + (n - 1) * 62, y + 30, 56, 48), str(n),
                                lambda _pos, n=n: self.battle_do(b.power(n)), hint=f"{n * p.spell.cost} pts")
            elif p.ask == "group":
                self.text(f"{p.label}: pick the target group, by click or number.", (inner.x, y + 2), "body", C.TEXT)
                live = [grp for grp in b.groups if grp.index in p.groups]
                tw = min(170, room // max(1, len(live)) - 6)
                for k, grp in enumerate(live):
                    number = b.groups.index(grp) + 1
                    self.button(pygame.Rect(inner.x + k * (tw + 6), y + 30, tw, 48), grp.name,
                                lambda _pos, i=grp.index: self.battle_do(b.target(i)), hint=str(number))
            else:
                self.text(f"{p.label}: pick who receives it, by click or number.", (inner.x, y + 2), "body", C.TEXT)
                tw = room // max(1, len(g.party)) - 6
                for k, ally in enumerate(g.party):
                    self.button(pygame.Rect(inner.x + k * (tw + 6), y + 30, tw, 48), ally.name,
                                lambda _pos, k=k: self.battle_do(b.ally(k)), hint=str(k + 1), dim=not ally.alive)
            return
        verbs = b.verbs()
        keys = {combat.FIGHT: "F", combat.PARRY: "P", combat.SPELL: "S", combat.USE: "U", combat.RUN: "R",
                combat.HIDE: "H", combat.BERSERK: "B", combat.BREATHE: "A", combat.DISPEL: "D", combat.SWITCH: "W", combat.TAME: "T"}
        shown = list(combat.VERBS[:5]) + [v for v in combat.VERBS[5:] if v in verbs]
        n = len(shown) + 1
        bw = (inner.w - 6 * (n - 1)) // n
        for k, verb in enumerate(shown):
            box = pygame.Rect(inner.x + k * (bw + 6), y, bw, 52)
            if verb in verbs:
                self.button(box, combat.LABELS[verb], lambda _pos, verb=verb: self.battle_order(verb),
                            hint=keys[verb] + (f"  {b.run_chance()} %" if verb == combat.RUN else f"  {b.tame_chance()} %" if verb == combat.TAME else ""))
            else:
                pygame.draw.rect(self.screen, C.BORDER, box, 1, border_radius=4)
                self.text(combat.LABELS[verb], (box.centerx, box.centery - 9), "bold", C.FAINT, "center")
        if b.orders:
            self.button(pygame.Rect(inner.x + len(shown) * (bw + 6), y, bw, 52), "Back", lambda _pos: self.battle_back(),
                        hint="BKSP")
        else:
            self.button(pygame.Rect(inner.x + len(shown) * (bw + 6), y, bw, 52), "Repeat", lambda _pos: self.battle_do(b.repeat()),
                        hint="ENTER")
        y += 62
        notes = []
        if c.spells:
            notes.append(f"Spell: {c.spells[min(g.selected_spell, len(c.spells) - 1)].name}")
        usable = [it for it in c.inventory if it.usable]
        picked = c.inventory[min(g.selected_item, len(c.inventory) - 1)] if c.inventory else None
        if usable:
            notes.append(f"Use: {(picked if picked.usable else usable[0]).name}")
        if c.ammo:
            notes.append(f"Shooting: {c.ammo}")
        if notes:
            self.text("   ".join(notes), (inner.x, y), "small", C.DIM, max_width=inner.w)
        if c.attacks:
            self.text("Attack: " + "; ".join(c.attacks), (inner.x, y + 18), "small", C.DIM, max_width=inner.w)
        self.text(b.run_note() + (" Shift+R: all run." if combat.RUN in verbs else ""), (inner.x, y + 36), "small", C.DIM, max_width=inner.w)
        self.text("Enter: all as last round, or fight. Pick spells and things to use in the tabs above.", (inner.x, y + 54), "small", C.DIM, max_width=inner.w)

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
        n = max(len(g.party), PARTY_SIZE)
        cell_w = (rect.w - pad * (n + 1)) // max(1, n)
        for i, c in enumerate(g.party):                      # party strip: one cell per character
            cell = pygame.Rect(rect.x + pad + i * (cell_w + pad), rect.y + pad, cell_w, 58)
            active = i == g.active
            pygame.draw.rect(self.screen, C.PANEL_HI if active else C.BG, cell, border_radius=4)
            pygame.draw.rect(self.screen, C.ACCENT if active else C.BORDER, cell, 1, border_radius=4)
            self.text(f"{i + 1} {c.name}", (cell.x + 6, cell.y + 4), "bold", C.TEXT if c.alive else C.DIM, max_width=cell.w - 10)
            side = 34 if self.retro and self.portrait(c, cell.x + 2, cell.y + 22, 32) else 0
            order = g.battle.orders.get(i) if g.battle is not None else None
            note = order[0] if order else "Level!" if c.owes_choices and g.creation is None else f"{c.race} {c.profession}"
            if side and note.startswith(c.race):
                note = SHORT_CLASS.get(c.profession, c.profession)       # the race can be seen
            if side and order:
                note = re.split(" at | on ", note)[0]     # what fits beside the picture; the target shows in the log
            self.text(note, (cell.x + 6 + side, cell.y + 22), "small", C.DIM if note in (c.profession, SHORT_CLASS.get(c.profession), f"{c.race} {c.profession}") else C.ACCENT,
                      max_width=cell.w - 6 - side)
            self.bar(pygame.Rect(cell.x + 6 + side, cell.y + 40, cell.w - 12 - side, 6), c.hp, c.hp_max, C.HP)
            self.bar(pygame.Rect(cell.x + 6 + side, cell.y + 48, cell.w - 12 - side, 5), c.stamina, c.stamina_max, C.STAMINA)
            self.hits.append((cell, lambda _pos, i=i: self.select_character(i)))
        y = rect.y + pad + 58 + pad
        widths = [self.fonts["bold"].size(name)[0] for name in TABS]
        spare, x = (rect.w - pad * 2 - sum(widths)) / len(TABS), float(rect.x + pad)
        for i, name in enumerate(TABS):                      # each as wide as its word needs, and an equal share of the rest
            self.button(pygame.Rect(round(x), y, round(widths[i] + spare) - 4, 28), name,
                        lambda _pos, i=i: setattr(self, "tab", i), active=i == self.tab)
            x += widths[i] + spare
        body = pygame.Rect(rect.x + pad, y + 36, rect.w - pad * 2, rect.bottom - y - 36 - pad)
        clip = self.screen.get_clip()
        self.screen.set_clip(body)
        if g.character is None:
            self.paragraph("Nobody has joined yet. Create a character on the left, or take the ready-made companions.",
                           body.x, body.y, body.w, "body", C.DIM)
        else:
            (self.tab_character, self.tab_inventory, self.tab_spellbook, self.tab_skills, self.tab_journal,
             self.tab_quests, self.tab_reputation)[self.tab](body)
        self.screen.set_clip(clip)

    def portrait(self, c, x: int, y: int, size: int) -> bool:
        """The figure of a character, or only head and shoulders where it is small; grey when dead."""
        image = art.figure(c.look, size, bust=size < 40) if c.look else None
        if image is None:
            return False
        self.screen.blit(image if c.alive else pygame.transform.grayscale(image), (x, y))
        return True

    def select_character(self, i: int) -> None:
        b = self.game.battle
        if b is not None and b.pending is not None and b.pending.ask == "ally":
            return self.battle_do(b.ally(i))
        if (b is not None and b.state == combat.ONGOING) or self.game.levelup is not None:
            return                                   # the sheet follows the character whose turn it is
        if 0 <= i < len(self.game.party):
            self.game.active = i

    def stat_bar(self, label: str, value: int, maximum: int, x: int, y: int, width: int, colour) -> None:
        self.text(label, (x, y), "body", C.DIM)
        used = self.text(f"{value} / {maximum}", (x + width, y), "body", C.TEXT, "right")
        self.bar(pygame.Rect(x + 96, y + 3, width - 96 - max(100, used + 10), 12), value, maximum, colour)

    def tab_character(self, r: pygame.Rect) -> None:
        c = self.game.character
        self.text(c.name, (r.x, r.y), "title", C.ACCENT)
        self.text(f"Level {c.level} {c.race} {c.profession}", (r.right, r.y - 2), "body", C.TEXT, "right")
        self.text(rpg.realm_title(c.level), (r.right, r.y + 13), "small", C.DIM, "right")
        y = r.y + 34
        side = 72 if self.retro and self.portrait(c, r.x, y - 2, 64) else 0
        for label, v, m, colour in (("Hit points", c.hp, c.hp_max, C.HP), ("Stamina", c.stamina, c.stamina_max, C.STAMINA),
                                    ("Experience", c.xp, c.xp_next, C.XP)):
            self.stat_bar(label, v, m, r.x + side, y, r.w - side, colour)
            y += 22
        y += 8
        col = (r.w - 24) // 2
        x2 = r.x + col + 24
        self.text("Attributes", (r.x, y), "bold", C.ACCENT)
        self.text("Spell points", (x2, y), "bold", C.ACCENT)
        ya = yb = y + 22
        for name in ATTRIBUTES:
            v = c.attributes.get(name, 0)
            self.text(name, (r.x, ya), "body", C.DIM)
            self.bar(pygame.Rect(r.x + 96, ya + 4, col - 96 - 34, 10), v, 20, C.SCORE)
            self.text(str(v), (r.x + col, ya), "body", C.TEXT, "right")
            ya += 20
        dao = "none yet" if not c.element else c.higher_dao or c.element + (f" and {c.path}" if c.path else "")
        strong, weak = c.roots[0] if c.roots else "", " and ".join(c.roots[1:])
        roots = f"{strong or 'even'}" + (f", {'closed' if c.closed else 'weak in'} {weak}" if weak else ", all open" if not strong else "")
        rows = [("Arts", ", ".join(f"{name} {depth}" for name, depth, _ in c.arts) or "none yet") if c.beast else ("Dao", dao), ("Roots", roots)] + ([("Body", c.body_short)] if c.body_short else [])
        for label, value in rows:
            self.text(label, (r.x, ya), "body", C.DIM)
            self.text(value, (r.x + col, ya), "body", C.TEXT, "right", max_width=col - 50)
            ya += 19 if c.body_short else 20
        for realm in REALMS:
            cur, top = c.spell_points.get(realm, [0, 0])
            self.text(realm, (x2, yb), "body", C.DIM if top else C.FAINT)
            self.bar(pygame.Rect(x2 + 62, yb + 4, col - 62 - 58, 10), cur, top, C.REALM[realm])
            self.text(f"{cur} / {top}" if top else "none", (x2 + col, yb), "body", C.TEXT if top else C.FAINT, "right")
            yb += 20
        yb += 8
        for label, value in (("Armor class", str(c.armor_class)), ("Gold", str(c.gold)),
                             ("Carried", f"{c.load:.0f} of {c.capacity:.0f} lb"), ("Condition", ", ".join(c.conditions) or "healthy")):
            self.text(label, (x2, yb), "body", C.DIM)
            self.text(value, (x2 + col, yb), "body", C.TEXT, "right")
            yb += 20
        y = max(ya, yb) + (4 if c.body_short else 10)
        if c.beast:
            self.text("Spirit beast", (r.x, y), "bold", C.ACCENT)
            lines = [c.beast[:1].upper() + c.beast[1:] + ".", *(f"Attack: {t}." for t in c.attacks), *(f"{what}: {words}." for what, words in c.body if what != "Sees"),
                     (f"Follows {c.master}. " if c.master else "") + (
                         f"{c.art_points} point{'s' * (c.art_points != 1)} to spend on arts: Level (V)." if c.art_points else
                         "Its arts and its core are under Skills.")]
            y += 22
            for line in lines:
                y = self.paragraph(line, r.x, y, r.w, "body", C.TEXT) + 2
            return
        self.text("Equipment", (r.x, y), "bold", C.ACCENT)
        y += 22
        for i, slot in enumerate(EQUIP_SLOTS):
            x = r.x if i % 2 == 0 else x2
            item = c.equipment.get(slot)
            self.text({"Accessory": "Trinket", "Accessory2": "Trinket 2"}.get(slot, slot), (x, y), "body", C.DIM)
            self.text(item or "empty", (x + 84, y), "body", C.TEXT if item else C.FAINT, max_width=col - 84)
            if i % 2:
                y += 20
    def cycle_tab(self) -> None:
        self.tab = (self.tab + 1) % len(TABS)

    def list_row(self, row: pygame.Rect, selected: bool, on_click) -> None:
        if selected:
            pygame.draw.rect(self.screen, C.PANEL_HI, row, border_radius=3)
            pygame.draw.rect(self.screen, C.ACCENT, row, 1, border_radius=3)
        elif row.collidepoint(pygame.mouse.get_pos()):
            pygame.draw.rect(self.screen, C.HOVER, row, border_radius=3)
        self.hits.append((row, on_click))

    def sheet_list(self, r: pygame.Rect, rows: list, picked: int, foot: int) -> pygame.Rect:
        """A list in the sheet that scrolls, above ``foot`` pixels for the words on the picked row. ``rows``: (draw, row number
        or None for a heading). The wheel moves it freely; when the choice changes, the picked row comes into view."""
        fit = max(3, (r.h - foot) // ROW_H)
        now = (self.tab, id(self.game.member), picked, fit, len(rows))
        at = next((k for k, (_, i) in enumerate(rows) if i == picked), 0)
        if now != self._sheet_seen:
            self._sheet_seen = now
            if at < self.sheet_scroll or self.sheet_scroll + fit <= at:
                self.sheet_scroll = at - fit + 1 if at >= self.sheet_scroll + fit else at
            if at and rows[at - 1][1] is None and self.sheet_scroll == at:
                self.sheet_scroll = at - 1                # with its heading
        self.sheet_scroll = max(0, min(self.sheet_scroll, len(rows) - fit))
        wide = pygame.Rect(r.x, r.y, r.w - (12 if len(rows) > fit else 0), ROW_H - 1)
        for k, (paint, _) in enumerate(rows[self.sheet_scroll:self.sheet_scroll + fit]):
            paint(wide.move(0, k * ROW_H))
        if len(rows) > fit:                               # where in the list this is
            h = fit * ROW_H
            pygame.draw.rect(self.screen, C.WELL, (r.right - 6, r.y, 6, h), border_radius=3)
            pygame.draw.rect(self.screen, C.DIM, (r.right - 6, r.y + h * self.sheet_scroll // len(rows), 6, max(12, h * fit // len(rows))), border_radius=3)
        y = r.y + min(fit, len(rows)) * ROW_H + 6
        pygame.draw.line(self.screen, C.BORDER, (r.x, y), (r.right, y))
        return pygame.Rect(r.x, y + 8, r.w, r.bottom - y - 8)

    def sheet_step(self, step: int) -> None:
        """Pick the row above or below in the pack or the spellbook."""
        g = self.game
        if g.character is None:
            return
        if TABS[self.tab] == "Inventory":
            g.selected_item += step
        else:
            g.selected_spell += step

    def tab_inventory(self, r: pygame.Rect) -> None:
        g, c = self.game, self.game.character
        self.text(f"{c.name}'s pack", (r.x, r.y), "title", C.ACCENT)
        self.text(f"{c.load:.0f} of {c.capacity:.0f} lb    {c.gold} gold", (r.right, r.y + 3), "body", C.TEXT, "right")
        s = c.space
        full = s["used"] >= s["slots"]
        self.text(f"{s['used']} of {s['slots']} slots" + "".join(f"    {SORT_NAMES[k['sort']]} {k['used']} of {k['slots']}" for k in s["special"]),
                  (r.x, r.y + 26), "small", C.HP if full else C.TEXT, max_width=r.w - 120)
        self.text(f"{len(s['bags'])} of {s['bags_most']} bags", (r.right, r.y + 26), "small", C.DIM, "right")
        y = r.y + 48
        if not c.inventory:
            self.text("A beast carries nothing." if c.beast else "The pack is empty.", (r.x, y + 4), "body", C.DIM)
            return
        edge = r.right - 12
        for label, x, align in (("Item", r.x + 30, "left"), ("Kind", edge - 190, "left"), ("Qty", edge - 80, "right"),
                                ("Weight", edge - 6, "right")):
            self.text(label, (x, y), "small", C.DIM, align)

        def heading(label: str):
            return lambda row: self.text(label, (row.x, row.y + 3), "bold", C.ACCENT)

        def thing(i: int, item):
            def paint(row: pygame.Rect) -> None:
                self.list_row(row, i == g.selected_item, lambda _pos: setattr(g, "selected_item", i))
                if item.equipped or item.loaded:
                    self.text("E" if item.equipped else "L", (row.x + 8, row.y + 2), "bold", C.ACCENT)
                colour = C.CURSED if item.cursed else C.MAGIC if item.magical else C.TEXT if item.can_use else C.DIM
                if self.retro:
                    self.icon(art.item(item.key, item.kind, item.name, 22), row.x + 26, row.y)
                self.text(item.name, (row.x + (54 if self.retro else 30), row.y + 2), "body", colour, max_width=edge - row.x - 252)
                self.text(KIND_WORDS.get(item.kind, item.kind), (edge - 190, row.y + 2), "body", C.DIM)
                self.text(str(item.qty), (edge - 80, row.y + 2), "body", C.TEXT, "right")
                self.text(f"{item.weight * item.qty:.1f}", (edge - 6, row.y + 2), "body", C.TEXT, "right")
            return paint

        rows, last = [], None
        for i, item in enumerate(c.inventory):
            if group_of(item) != last:
                last = group_of(item)
                rows.append((heading(GROUPS[last][0] if last < len(GROUPS) else "Other things"), None))
            rows.append((thing(i, item), i))
        lying = g.on_ground()
        if lying:
            rows.append((heading("On the ground (click to pick up)"), None))
            rows += [(self.ground_row(it, n, edge), None) for it, n in lying]
        item = c.inventory[g.selected_item]
        words = self.wrap(item.description or "Nothing special.", r.w - (76 if self.retro else 0))
        line = self.fonts["body"].get_linesize()
        if len(words) > DETAIL:                           # a sack full of materials
            words = words[:DETAIL - 1] + [words[DETAIL - 1] + " ..."]
        sort = g.can_sort_packs
        foot = 14 + max(64 if self.retro else 0, DETAIL * line + 20) + (18 if c.ammo else 0) + (32 if sort else 0)
        below = self.sheet_list(pygame.Rect(r.x, y + 18, r.w, r.bottom - y - 18), rows, g.selected_item, foot)
        x, y = below.x, below.y
        if self.retro:                                    # the chosen piece at double size, the words beside it
            self.icon(art.item(item.key, item.kind, item.name, 64), x, y - 2)
            x += 76
        for w in words:
            self.text(w, (x, y), "body", C.TEXT)
            y += line
        hint = "Use (U) loads it." if item.kind == "ammo" else \
            ("Use (U) puts it away." if item.equipped else "Use (U) equips it.") if item.slot else \
            "Use (U) uses it." if item.usable else ""
        if not item.can_use:
            hint = f"{c.name} cannot use this."
        self.text(f"{hint} E marks worn items, L the loaded ammunition.".strip(), (x, y + 2), "small", C.DIM, max_width=below.right - x)
        y = max(y + 20, below.y + (64 if self.retro else 0))
        if c.ammo:
            self.text(f"In hand: {c.ammo}", (below.x, y), "small", C.DIM)
            y += 18
        if sort:
            y = r.bottom - 28
            for k, (label, key, run) in enumerate((("Give to", "Shift+G", self.ask_give), ("Drop", "Shift+D", self.ask_leave))):
                self.button(pygame.Rect(below.x + k * 158, y, 150, 28), f"{label} ({key})", lambda _pos, run=run: run())
            self.text("Shift+arrows or wheel", (below.right, y + 7), "small", C.DIM, "right", max_width=below.w - 320)

    def ground_row(self, it, n: int, edge: int):
        """A row for something that lies here; a click picks it up."""
        def paint(row: pygame.Rect) -> None:
            self.list_row(row, False, lambda _pos: self.game.pick_up(it.key))
            if self.retro:
                self.icon(art.item(it.key, it.kind, it.name, 22), row.x + 26, row.y)
            self.text(it.name, (row.x + (54 if self.retro else 30), row.y + 2), "body", C.DIM, max_width=edge - row.x - 252)
            self.text(KIND_WORDS.get(it.kind, it.kind), (edge - 190, row.y + 2), "body", C.DIM)
            self.text(str(n), (edge - 80, row.y + 2), "body", C.DIM, "right")
            self.text(f"{it.weight * n:.1f}", (edge - 6, row.y + 2), "body", C.DIM, "right")
        return paint

    def _to_part_with(self, title: str, then) -> None:
        """Which thing, and how many of it: ask what is still open, then go on with ``then(key, n, words)``."""
        g = self.game
        c = g.character
        if c is None or not c.inventory or not g.can_sort_packs:
            return
        item, back = c.inventory[g.selected_item], ("Cancel", pygame.K_ESCAPE, None)

        def how_many(key: str, name: str, have: int) -> None:
            if have < 2:
                then(key, 1, name)
                return
            half = have // 2
            some = [(f"One {name}", lambda: then(key, 1, name))]
            if half > 1:
                some.append((f"Half: {half}", lambda: then(key, half, f"{name} x{half}")))
            self.ask(title, f"{c.name} has {have} of {name}. How many?", [("All of them", pygame.K_RETURN, lambda: then(key, have, f"{name} x{have}")), back], some)

        if item.parts:                                    # the row stands for many things
            rows = [(f"{name} x{n}", lambda k=k, name=name, n=n: how_many(k, name, n)) for k, name, n in item.parts[:9]]
            self.ask(title, "Which of the crafting materials?" + (" The nine largest heaps are listed." if len(item.parts) > 9 else ""),
                     [("All of them", pygame.K_RETURN, lambda: then("", None, "all crafting materials")), back], rows)
        elif not item.key:
            g.say(f"The {item.name} belongs to the party as a whole.")
        elif item.equipped:
            then(item.key, None if item.kind == "weapon" and item.qty > 1 else 1, item.name)
        else:
            how_many(item.key, item.name, item.qty)

    def ask_give(self) -> None:
        """Who gets the picked thing?"""
        def whom(key: str, n: int | None, words: str) -> None:
            g = self.game
            others = [(i, m) for i, m in enumerate(g.rpg.members) if i != g.active and m.alive and not m.is_beast]
            if not others:
                g.say("Nobody else can take it.")
                return
            self.ask("Give to whom?", f"{g.character.name} hands over: {words}.", [("Cancel", pygame.K_ESCAPE, None)],
                     [(self.bearer(i, key), lambda i=i: g.give_to(i, key, n)) for i, _ in others])
        self._to_part_with("Give away", whom)

    def ask_leave(self) -> None:
        """Leave the picked thing behind?"""
        def sure(key: str, n: int | None, words: str) -> None:
            g = self.game
            asked = " A quest asks for it." if key in g.quests.wanted() else ""
            self.ask("Leave it behind?", f"{g.character.name} drops: {words}. It lies here for a day.{asked}",
                     [("Drop it", pygame.K_RETURN, lambda: g.drop(key, n)), ("Keep it", pygame.K_ESCAPE, None)])
        self._to_part_with("Drop", sure)

    def bearer(self, i: int, key: str) -> str:
        """One line on a member who might take a thing: the burden, and what the thing would be to them."""
        m = self.game.rpg.members[i]
        words = f"{m.name}, {m.space.used} of {m.space.slots} slots, {m.load:.0f} of {m.carrying_capacity:.0f} lb"
        it = rpg.ITEM_BY_KEY.get(key)
        if it is not None and not m.room_for(it):
            return words + ", no room"
        if it is None or not (it.slot or it.usable):
            return words
        if not m.can_use(it):
            return words + ", cannot use it"
        now = m.equipment.get(it.slot) if it.slot else None
        return words + (f", has {now.name}" if now is not None else ", has nothing there" if it.slot else "")

    def ask_make(self, hired: bool = False) -> None:
        """Work at the bench. A new rune wipes off the old one, and a new piece needs an owner: ask before."""
        g, shop = self.game, self.game.workshop
        lost = shop.lost_rune() if shop.ready(hired) else None
        if lost:
            _, target = shop.current()
            self.ask("Replace the rune?", f"{target.item.name} carries the rune {lost}. A piece holds only one: the old rune is lost.",
                     [("Replace it", pygame.K_RETURN, lambda: g.craft_for(None, hired)), ("Leave it", pygame.K_ESCAPE, None)])
        elif shop.ready(hired) and shop.asks_owner:
            recipe, _ = shop.current()
            self.ask("Who is it for?", f"{recipe.name}: who gets it when the work is done?",
                     [("Whoever it suits best", pygame.K_RETURN, lambda: g.craft_for(None, hired)), ("Cancel", pygame.K_ESCAPE, None)],
                     [(self.bearer(i, recipe.item.key), lambda i=i: g.craft_for(i, hired)) for i, m in enumerate(g.rpg.members) if m.alive and not m.is_beast])
        else:
            g.craft_for(None, hired)

    def tab_spellbook(self, r: pygame.Rect) -> None:
        g, c = self.game, self.game.character
        self.text(f"{c.name}'s spellbook", (r.x, r.y), "title", C.ACCENT)
        y = r.y + 32
        if not c.spells:
            self.text(f"{c.name} knows no spells.", (r.x, y), "body", C.DIM)
            return

        def heading(realm: str):
            def paint(row: pygame.Rect) -> None:
                cur, top = c.spell_points.get(realm, [0, 0])
                pygame.draw.rect(self.screen, C.REALM[realm], (row.x, row.y + 5, 10, 12))
                self.text(realm, (row.x + 18, row.y + 2), "bold", C.TEXT)
                self.bar(pygame.Rect(row.right - 216, row.y + 6, 120, 10), cur, top, C.REALM[realm])
                self.text(f"{cur} / {top}", (row.right - 6, row.y + 2), "body", C.TEXT, "right")
            return paint

        def spell(i: int, s):
            def paint(row: pygame.Rect) -> None:
                self.list_row(row, i == g.selected_spell, lambda _pos: setattr(g, "selected_spell", i))
                enough = c.spell_points.get(s.realm, [0, 0])[0] >= s.cost
                self.text(s.name, (row.x + 30, row.y + 2), "body", C.TEXT if enough else C.DIM, max_width=row.w - 290)
                self.text(f"level {s.level}", (row.right - 250, row.y + 2), "body", C.DIM)
                self.text(f"{s.cost} pts" + (f", power to {s.max_power}" if s.max_power > 1 else ""), (row.right - 6, row.y + 2),
                          "body", C.TEXT, "right")
            return paint

        rows = []
        for realm in REALMS:
            known = [(i, s) for i, s in enumerate(c.spells) if s.realm == realm]
            rows += [(heading(realm), None)] * bool(known) + [(spell(i, s), i) for i, s in known]
        words = c.spells[g.selected_spell].description or "No description."
        foot = 14 + (DETAIL - 1) * self.fonts["body"].get_linesize() + 18
        below = self.sheet_list(pygame.Rect(r.x, y, r.w, r.bottom - y), rows, g.selected_spell, foot)
        y = self.paragraph(words, below.x, below.y, below.w)
        self.text("Cast (C) casts it in camp, Spell (S) in battle. Shift+arrows or the wheel move through the list.", (below.x, y + 4),
                  "small", C.DIM, max_width=below.w)

    def tab_skills(self, r: pygame.Rect) -> None:
        c = self.game.character
        if c.beast:
            self.beast_skills(r, c)
            return
        self.text(f"{c.name}'s skills", (r.x, r.y), "title", C.ACCENT)
        if c.body:                                          # blood and body below the skills, in full
            lines = [(label, line) for label, words in c.body
                     for label, line in [(label if not i else "", s) for i, s in enumerate(self.wrap(words[:1].upper() + words[1:] + ".", r.w - 84, "small"))]]
            y = r.bottom - 16 * len(lines) - 4
            for k, (label, line) in enumerate(lines):
                self.text(label, (r.x, y + 16 * k), "small", C.ACCENT)
                self.text(line, (r.x + 84, y + 16 * k), "small", C.TEXT)
            r = pygame.Rect(r.x, r.y, r.w, y - r.y - 6)
        gap = 16
        col = (r.w - gap * (len(SKILL_CATEGORIES) - 1)) // len(SKILL_CATEGORIES)
        for k, cat in enumerate(SKILL_CATEGORIES):
            x, y = r.x + k * (col + gap), r.y + 34
            self.text(cat, (x, y), "bold", C.ACCENT)
            y += 24
            skills = sorted((s for s in c.skills if s.category == cat and (s.value or s.trainable)), key=lambda s: -s.value)
            if not skills:
                self.text("none", (x, y), "body", C.DIM)
            step = min(44, (r.bottom - y) // max(1, len(skills)))       # a long column moves closer together
            tight = max(0, 42 - step)
            for s in skills:
                self.text(s.name, (x, y), "body", C.TEXT, max_width=col)
                used = self.text(f"{s.value}/{s.cap}", (x + col, y + 26 - tight), "small", C.ACCENT if s.value >= s.cap else C.TEXT, "right")
                self.bar(pygame.Rect(x, y + 20 - tight // 2, col, 5 - tight // 3), s.value, s.cap, C.XP)
                self.text(f"{s.tier}, {s.branch}" if s.branch else s.tier, (x, y + 26 - tight), "small", C.DIM, max_width=col - used - 6)
                y += step

    def beast_skills(self, r: pygame.Rect, c) -> None:
        """What a spirit beast has learned and fed on, and how it goes on from here."""
        self.text(f"{c.name}'s arts", (r.x, r.y), "title", C.ACCENT)
        y = r.y + 34
        for name, depth, words in c.arts:
            self.text(name, (r.x, y), "bold", C.TEXT)
            self.text(f"depth {depth} of {len(rpg.AGES)}", (r.right, y), "small", C.DIM, "right")
            y = self.paragraph(words[:1].upper() + words[1:] + ".", r.x, y + 19, r.w) + 6
        if not c.arts:
            y = self.paragraph("It has learned no art yet.", r.x, y, r.w, "body", C.DIM) + 6
        n = c.art_points
        y = self.paragraph(f"{n} point{'s' * (n != 1)} to spend: Level (V)." if n else "A new point comes every fourth level.", r.x, y, r.w, "body",
                           C.ACCENT if n else C.DIM) + 14
        grade, gives, asks = c.core
        self.text(f"Core of grade {grade}" if grade else "Raw core", (r.x, y), "bold", C.ACCENT)
        y = self.paragraph((gives[:1].upper() + gives[1:] + ". " if grade else "") + asks + ". Essence is fed under Beasts (P).", r.x, y + 22, r.w) + 14
        self.text("Age", (r.x, y), "bold", C.ACCENT)
        self.paragraph(f"{c.race}. Beasts are grown at level 20 and ancient at level 40. Each age strengthens the blood and opens a deeper level of the arts.",
                       r.x, y + 22, r.w)

    def tab_journal(self, r: pygame.Rect) -> None:
        g = self.game
        tx, ty = g.tile_xy
        t = g.world.tile(tx, ty)
        self.text("Journal", (r.x, r.y), "title", C.ACCENT)
        self.text(g.clock_label(), (r.right, r.y + 3), "body", C.TEXT, "right")
        self.button(pygame.Rect(r.x + 110, r.y, 88, 25), "Save (F5)", lambda _pos: self.save_here(), dim=not g.can_save)
        self.button(pygame.Rect(r.x + 204, r.y, 88, 25), "Load (F9)", lambda _pos: self.ask_load())
        y = r.y + 32
        rows = (("Place", g.place_name()), ("Biome", nice(t.biome)), ("World tile", f"{tx}, {ty}"),
                ("Position", f"{g.x}, {g.y}"), ("Elevation", f"{t.elevation_m:.0f} m"),
                ("Climate", f"{t.temperature_c:.0f} °C, {t.rainfall_mm:.0f} mm rain"),
                ("Surroundings", f"{t.alignment}, savagery {t.savagery:.0f}, qi {t.arcane_flux:.0f}"),
                ("Danger", f"tier {int(g.world.fields['danger'][ty, tx])} of 9, monster level {g.danger_level():.1f} here, "
                           f"{float(g.world.fields['wild_level'][ty, tx]):.0f} in the wilds"))
        near = g.nearest_dungeon()
        if near is not None:
            site, dx, dy = near
            steps = max(abs(dx), abs(dy))
            rows += (("Dungeon", f"below {site.name}, " + (f"{count(steps, 'step')} {direction(dx, dy)}" if steps else "right here")),)
        hum = g.stones.sense(g.x, g.y) if g.delve is None and g.journey is None else None
        if hum is not None:
            rows += (("Hum", f"an array stone, {count(hum[1], 'step')} {direction(*hum[2:])}"),)
        for label, value in rows:
            self.text(label, (r.x, y), "body", C.DIM)
            self.text(value, (r.x + 110, y), "body", C.TEXT, max_width=r.w - 110)
            y += 20
        flora = g.world.flora(tx, ty)
        trees = ", ".join(nice(name) for name, _share in flora.get("tree", [])[:5])
        if trees:
            self.text("Trees", (r.x, y), "body", C.DIM)
            self.text(trees, (r.x + 110, y), "body", C.TEXT, max_width=r.w - 110)
            y += 20
        y += 10
        self.text("Creatures in sight", (r.x, y), "bold", C.ACCENT)
        y += 22
        seen: dict[str, tuple] = {}
        for found in g.creatures_near(30) if g.delve is None else []:
            seen.setdefault((found[3].species, found[3].aspect), found)
        if not seen:
            self.text("none", (r.x, y), "body", C.DIM)
            y += 20
        for d, dx, dy, c in list(seen.values())[:5]:
            if self.retro:
                self.icon(art.creature(c.species, 20, aspect=c.aspect), r.x - 4, y - 1)
            else:
                pygame.draw.circle(self.screen, creature_colour(c), (r.x + 6, y + 9), 5)
            self.text(called(c.species, c.aspect), (r.x + 18, y), "body", C.TEXT, max_width=r.w - 280)
            self.text(f"{nice(c.kind)}, level {c.level}", (r.right - 250, y), "body", C.DIM, max_width=150)
            self.text(f"{d:.0f} {direction(dx, dy)}" if d >= 1 else "here", (r.right, y), "body", C.TEXT, "right")
            y += 20
        y += 10
        self.text("Known places nearby", (r.x, y), "bold", C.ACCENT)
        y += 22
        W = g.cfg.width

        def dist(s) -> float:
            dx = abs(s.x - tx)
            if g.cfg.wrap_x:
                dx = min(dx, W - dx)
            return (dx * dx + (s.y - ty) ** 2) ** 0.5

        for s in sorted(g.world.sites, key=dist)[:4]:
            state = f"ruined in {s.ruined}" if s.ruined is not None else f"founded {s.founded}" if s.kind != "lair" else ""
            self.text(s.name, (r.x, y), "body", C.TEXT, max_width=r.w - 280)
            self.text(f"{nice(s.kind)}, {state}" if state else nice(s.kind), (r.right - 270, y), "body", C.DIM, max_width=200)
            self.text(count(round(dist(s)), "tile") if dist(s) else "here", (r.right, y), "body", C.TEXT, "right")
            y += 20

    def tab_quests(self, r: pygame.Rect) -> None:
        """The quests the party has taken, and where each of them stands."""
        g = self.game
        self.text("Quests", (r.x, r.y), "title", C.ACCENT)
        self.text(f"{g.quests.finished} finished", (r.right, r.y + 3), "body", C.DIM, "right")
        y = r.y + 32
        if not g.quests.open:
            self.paragraph("The party has no quest. Every village, town and city has a mission hall, next to its inn.",
                           r.x, y, r.w, "body", C.DIM)
        self.quest_scroll = max(0, min(self.quest_scroll, len(g.quests.open) - 1))
        for k, q in enumerate(g.quests.open[self.quest_scroll:]):
            left = len(g.quests.open) - self.quest_scroll - k
            if y + 80 > r.bottom:                        # the window is too small for all of them
                self.text(f"{left} more, turn the mouse wheel", (r.right, r.bottom - 16), "small", C.ACCENT, "right")
                break
            self.text(q.title, (r.x, y), "bold", C.ACCENT if g.quests.ready(q, g.rpg) and q.kind != "letter" else C.TEXT, max_width=r.w - 190)
            if q.can_drop and not q.done:
                self.button(pygame.Rect(r.right - 54, y - 1, 54, 22), "Drop", lambda _pos, q=q: self.ask_drop(q))
            hours = g.quests.hours_left(q)
            if hours is not None:
                self.text(f"{hours // 24} d {hours % 24} h left", (r.right - 62, y + 1), "small", C.DIM if hours > 48 else C.WARN, "right")
            y = self.paragraph(g.quest_state(q), r.x, y + 20, r.w, "body", C.TEXT)
            y = self.paragraph(q.text, r.x, y, r.w, "small", C.DIM)
            y = self.paragraph(f"Level {q.level}. Reward: {g.quests.reward(q, g.rpg)}, paid by {g.payer_name(q)[:1].lower() + g.payer_name(q)[1:] if not q.person else g.payer_name(q)}.",
                               r.x, y, r.w, "small", C.DIM) + 12

    def standing_text(self, value: float, right: int, y: int, font: str = "body") -> int:
        """A standing as number and word, flush right. Returns its width."""
        colour = C.GRIM if value < -0.5 else C.ACCENT if value >= 25 else C.TEXT
        return self.text(f"{round(value):+d}  {standing_word(value)}" if round(value) else "0  neutral", (right, y), font, colour, "right")

    def tab_reputation(self, r: pygame.Rect) -> None:
        """What peoples, sects, organizations and towns think of the party. The mouse wheel turns the pages."""
        g, rep = self.game, self.game.reputation
        self.text("Reputation", (r.x, r.y), "title", C.ACCENT)
        self.text(", ".join(rep.title(k) for k in rep.joined.values()), (r.right, r.y + 3), "body", C.TEXT, "right", max_width=r.w - 150)
        rows: list[tuple] = [("head", "Peoples", "birth and deeds")]
        for p in rep.known_peoples():
            born, deeds = round(rep.blood(p)), round(rep.people(p) - rep.blood(p))
            rows.append(("row", people_name(p), rep.people(p), f"birth {born:+d}, deeds {deeds:+d}"))
        for kind, title in ((SECT, "Sects"), (ORGANIZATION, "Organizations")):
            rows.append(("head", title, "people, nearest hall"))
            for f in sorted((f for f in FACTIONS if f.kind == kind), key=lambda f: (f.key not in rep.joined.values(), -rep.faction(f.key))):
                near = min(rep.halls_of(f.key), key=lambda s: g.tiles_to(s), default=None)
                rows.append(("row", f.name + (f", {rep.title(f.key)}" if rep.rank(f.key) else ""), rep.faction(f.key),
                             f"{people_name(f.people)}. " + (f"Hall in {g._whereabouts(near)}" if near is not None else "No hall in this world")))
        towns = {s for s in g.guards.watches if g.guards.deeds(s)} | {s for s in g.keeps.holds if g.keeps.deeds(s)} | {stone.site for stone in g.stones.known if not stone.wild and stone.site is not None}
        rows.append(("head", "Towns the party knows", "people"))
        for s in sorted((g.world.sites[i] for i in towns), key=lambda s: g.tiles_to(s)):
            rows.append(("row", s.name, rep.town(s.id), f"{people_name(people_of(s.race))}, {g._whereabouts(s).split(', ', 1)[1]}"))
            if s.quarter:
                rows.append(("row", f"Half people of {s.name}", rep.quarter(s.id), quarter_name(s)))
        body, small = self.fonts["body"].get_linesize(), self.fonts["small"].get_linesize()
        height = {"head": body + 12, "row": body + small + 3}
        self.rep_scroll = max(0, min(self.rep_scroll, len(rows) - 1))
        y = r.y + 32
        for k, row in enumerate(rows[self.rep_scroll:]):
            if y + height[row[0]] > r.bottom - small:
                self.text(f"{len(rows) - self.rep_scroll - k} more, turn the mouse wheel", (r.right, r.bottom - small), "small", C.ACCENT, "right")
                break
            if row[0] == "head":
                self.text(row[1], (r.x, y + 6), "bold", C.ACCENT)
                self.text(row[2], (r.right, y + 8), "small", C.DIM, "right")
            else:
                used = self.standing_text(row[2], r.right, y)
                self.text(row[1], (r.x, y), "body", C.TEXT, max_width=r.w - used - 12)
                self.text(row[3], (r.x + 10, y + body), "small", C.DIM, max_width=r.w - 12)
            y += height[row[0]]

    def ask_drop(self, q) -> None:
        self.ask("Give up this quest?", f"{q.title}. It does not go back on the board.",
                 [("Give it up", pygame.K_g, lambda: self.game.drop_quest(q.id)), ("Keep it", pygame.K_k, None)])

    # -------------------------------------------------------------- log ----
    def draw_log(self, rect: pygame.Rect) -> None:
        self.panel(rect)
        self.text("Log", (rect.x + 10, rect.y + 6), "bold", C.ACCENT)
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
            self.text(line, (body.x, y), "body", C.TEXT if fresh else C.DIM)
            y += lh
        self.hits.append((rect, lambda _pos: None))

    # ---------------------------------------------------------- actions ----
    def draw_actions(self, rect: pygame.Rect) -> None:
        g = self.game
        if g.creation is not None:
            self.draw_creation_actions(rect)
            return
        if g.choosing:
            self.panel(rect)
            inner = rect.inflate(-20, -20)
            fine = g.can_start_in(g.world_cursor)
            self.text("Choose where to begin", (inner.x, inner.y), "title", C.ACCENT, max_width=inner.w)
            self.button(pygame.Rect(inner.x, inner.y + 36, 180, 48), "Start here", lambda _pos: g.settle(), hint="ENTER", dim=not fine)
            self.button(pygame.Rect(inner.x + 188, inner.y + 36, 180, 48), "Next place", lambda _pos: g.next_start(), hint="TAB")
            self.text(f"{g.place_name(g.world_cursor)}, {g.biome_name(g.world_cursor)}." if fine else "This is no place for beginners. Pick a star.",
                      (inner.x, inner.y + 96), "body", C.TEXT, max_width=inner.w)
            self.text("Numbered diamonds: dungeons of 3 floors per danger tier.",
                      (inner.x, inner.y + 118), "small", C.DIM, max_width=inner.w)
            return
        if g.levelup is not None:
            self.panel(rect)
            inner = rect.inflate(-20, -20)
            c = g.character
            self.text(f"{c.name}: {count(c.skill_points, 'skill point')} and {count(c.spell_picks, 'spell pick')} left.",
                      (inner.x, inner.y), "title", C.ACCENT, max_width=inner.w)
            self.button(pygame.Rect(inner.x, inner.y + 36, 180, 48), "Done", lambda _pos: g.close_levelup(), hint="ENTER")
            self.text("Unspent points stay with the character; Level up opens this again.", (inner.x, inner.y + 96),
                      "small", C.DIM, max_width=inner.w)
            return
        if g.battle is not None:
            self.draw_orders(rect)
            return
        if g.workshop is not None:
            craftview.draw_actions(self, rect)
            return
        if g.town is not None:
            self.panel(rect)
            inner = rect.inflate(-20, -20)
            c = g.character
            self.text(f"{c.name} trades: {c.gold} gold, party {g.party_gold()} gold.", (inner.x, inner.y), "title", C.ACCENT,
                      max_width=inner.w)
            self.button(pygame.Rect(inner.x, inner.y + 36, 180, 48), "Leave town", lambda _pos: g.leave_town(), hint="ESC")
            if g.town_shop() is not None and g.has_trophies:
                self.button(pygame.Rect(inner.x + 188, inner.y + 36, 180, 48), "Sell all trophies", lambda _pos: g.sell_trophies(),
                            hint="whole party")
            y = self.paragraph("Click a row to choose it. 1 to 6 picks who buys; the others chip in if needed. C casts, U uses what is picked "
                               "on the right.", inner.x, inner.y + 96, inner.w, "small", C.DIM)
            self.text(f"Supplies for camping: {g.supplies_text()}.", (inner.x, y + 4), "body", C.TEXT, max_width=inner.w)
            return
        if g.stone is not None:
            self.panel(rect)
            inner = rect.inflate(-20, -20)
            self.text(f"The party has {g.party_gold()} gold.", (inner.x, inner.y), "title", C.ACCENT, max_width=inner.w)
            self.button(pygame.Rect(inner.x, inner.y + 36, 180, 48), "Walk on", lambda _pos: g.leave_stone(), hint="ESC")
            return
        self.panel(rect)
        pad = 10
        inner = rect.inflate(-pad * 2, -pad * 2)
        cell = min(44, (inner.h - 8) // 3)
        pad_w = cell * 3 + 8
        for i, (label, dx, dy) in enumerate(_PAD):                      # movement pad
            b = pygame.Rect(inner.x + (i % 3) * (cell + 4), inner.y + (i // 3) * (cell + 4), cell, cell)
            if label:
                if self.crawling:                         # arrows instead of names: seen from the party there is no north
                    self.button(b, "", lambda _pos, dx=dx, dy=dy: self.step(dx, dy))
                    draw_walk(self.screen, b, dx, dy, C.TEXT)
                    continue
                if self.local is self.iso and g.mode == "local" and g.delve is None:       # named after where it leads
                    label = _PAD_NAME[self.iso.steer(dx, dy)]
                self.button(b, label, lambda _pos, dx=dx, dy=dy: self.step(dx, dy), dim=g.mode != "local")
            else:
                pygame.draw.circle(self.screen, C.ACCENT, b.center, 5)
        x0 = inner.x + pad_w + 14
        if g.delve is not None:
            self.draw_delve_actions(inner, x0)
            return
        if g.journey is not None:
            for i, a in enumerate(road_actions()):
                b = pygame.Rect(x0 + (i % 3) * 126, inner.y + (i // 3) * 62, 120, 56)
                self.button(b, a.label, lambda _pos, a=a: self.run_action(a), hint=a.hotkey.upper(),
                            dim=a.id == "level" and not (g.character and g.character.has_choices) or a.id == "take" and not g.on_ground())
            self.text(f"The party rests by the road. Heal up, then go on. Supplies: {g.supplies_text()}.", (x0, inner.y + 126), "small", C.DIM,
                      max_width=inner.right - x0)
            return
        zoom_w = 44
        grid_w = inner.right - x0 - zoom_w - 8
        cols = 7
        hidden = "enter" if g.mode == "world" else "travel"          # these two share a place: one is for each map
        shown = [a for a in self.actions if a.id != hidden and (a.id != "take" or g.on_ground()) and (a.id != "beasts" or g.has_beasts)]
        rows = (len(shown) + cols - 1) // cols
        bw, bh = (grid_w - 6 * (cols - 1)) // cols, min(56, (inner.h - 6 * (rows - 1)) // rows)
        for i, a in enumerate(shown):
            b = pygame.Rect(x0 + (i % cols) * (bw + 6), inner.y + (i // cols) * (bh + 6), bw, bh)
            label = "Local" if a.id == "map" and g.mode == "world" else a.label
            dim = (a.id == "travel") != (g.mode == "world") and a.id in ("travel", "look", "search", "gather", "dig", "craft")
            dim = dim or (a.id == "town" and not g.town_in_reach)
            dim = dim or (a.id == "enter" and g.entrance_here() is None and g.stone_here() is None)
            dim = dim or (a.id == "level" and not (g.character and g.character.has_choices))
            self.button(b, label, lambda _pos, a=a: self.run_action(a),
                        hint=g.camp_hint() if a.id == "rest" else g.light_hint if a.id == "light" else a.hotkey.upper(), dim=dim)
        zx = inner.right - zoom_w
        self.button(pygame.Rect(zx, inner.y, zoom_w, bh), "+", lambda _pos: self.change_zoom(1), hint="zoom")
        self.button(pygame.Rect(zx, inner.y + bh + 6, zoom_w, bh), "−", lambda _pos: self.change_zoom(-1), hint="zoom")
        y = inner.y + rows * (bh + 6) + 2
        if y + 16 <= inner.bottom:
            self.text("Arrows/WASD move · Tab sheet · F6 look · F7 angle · F10 ink" + (" · PgUp/PgDn turn" if self.local is self.iso else " · F9 load"),
                      (x0, y), "small", C.DIM, max_width=inner.right - x0)
        if y + 34 <= inner.bottom:
            self.text(f"Camping: {g.supplies_text()}. Light: {g.light_text()}.", (x0, y + 18), "small", C.TEXT, max_width=inner.right - x0)

    def draw_delve_actions(self, inner: pygame.Rect, x0: int) -> None:
        """What can be done on this spot of the dungeon."""
        g, cols = self.game, 5
        actions = delve_actions(g)
        rows = max(2, (len(actions) + cols - 1) // cols)
        bw, bh = (inner.right - x0 - 6 * (cols - 1)) // cols, min(56, (inner.h - 6 * (rows - 1)) // rows)
        for i, a in enumerate(actions):
            b = pygame.Rect(x0 + (i % cols) * (bw + 6), inner.y + (i // cols) * (bh + 6), bw, bh)
            self.button(b, a.label, lambda _pos, a=a: self.run_action(a), hint=a.hint or a.hotkey.upper(),
                        dim=a.id == "level" and not (g.character and g.character.has_choices))
        y = inner.y + rows * (bh + 6) + 2
        if y + 16 <= inner.bottom:
            floating = g.delve.view()["floating"]
            self.text("Who should try? The best comes first, Enter picks them." if g.delve_ask is not None else
                      f"The party floats for {floating} more steps." if floating else
                      "Up walks, left and right turn · N small plan · F8 plan" if self.crawling else
                      f"Click a known tile to walk there.{' F8 first person.' if self.retro else ''}",
                      (x0, y), "small", C.DIM, max_width=inner.right - x0)
        if y + 34 <= inner.bottom:
            self.text(f"Camping: {g.supplies_text()}. Light: {g.light_text()}.", (x0, y + 18), "small", C.TEXT, max_width=inner.right - x0)

    def ask_beasts(self) -> None:
        """The spirit beasts of the party: at its side and in the pouch."""
        g = self.game
        if not g.has_beasts or not g.can_teach:
            g.tell_beasts()
            return
        rows = [(f"{self.beast_words(b)}, {'rests in the pouch' if b in g.rpg.pouch else 'walks with the party'}", lambda b=b: self.ask_beast(b))
                for b in [m for m in g.rpg.members if m.is_beast] + g.rpg.pouch]
        self.ask("Spirit beasts", f"A beast takes the place of a party member. The pouch holds {rpg.POUCH_BEASTS} more, who rest and learn nothing.",
                 [("Close", pygame.K_ESCAPE, None)], rows)

    @staticmethod
    def beast_words(b) -> str:
        return f"{b.name}, {b.age} {b.kind.name}, level {b.level}, {f'{b.hp} of {b.max_hp} hit points' if b.alive else 'fallen'}"

    def ask_beast(self, b) -> None:
        g, resting = self.game, b in self.game.rpg.pouch
        n = b.art_points if b.open_arts else 0
        care = [(f"Teach it an art, {n} point{'s' * (n != 1)} to spend" if n else "Its arts", lambda: self.ask_arts(b)),
                (f"Feed its core with {rpg.CORE_PIECES} {rpg.core_food(meal).name}" if (meal := b.meal(g.rpg.members)) else f"Its core: {b.hunger[:1].lower()}{b.hunger[1:]}",
                 lambda: self.ask_meal(b))]
        if not g.can_change_places:                       # in a dungeon the pouch stays shut
            self.ask(self.beast_words(b), "The beast pouch stays shut here, but there is time for a lesson.", [("Back", pygame.K_ESCAPE, self.ask_beasts)], care)
            return
        full = len(g.rpg.members) >= PARTY_SIZE
        out = [m for m in g.rpg.members if m.is_beast]
        rows = [(f"Let it out instead of {m.name}", lambda m=m: g.let_out(b, m)) for m in out] if resting else []
        if resting and not full:
            rows.insert(0, ("Let it out", lambda: g.let_out(b)))
        if not resting:
            rows.append(("Let it rest in the pouch", lambda: g.call_back(b)))
        words = b.kind.text[:1].upper() + b.kind.text[1:] + "." + (" The party is full. A hero can stay at an inn to make room." if resting and full and not out else "")
        self.ask(self.beast_words(b), words, [("Rename", pygame.K_r, lambda: (g.rename_beast(b), self.ask_beast(b))),
                                              ("Set free", pygame.K_f, lambda: self.ask_free(b)), ("Back", pygame.K_ESCAPE, self.ask_beasts)], rows + care)

    def ask_arts(self, b) -> None:
        """The arts of a beast: what it knows, and what the next depth brings."""
        def words(a) -> str:
            depth = b.arts.get(a.key, 0)
            now = f"{a.name} {depth}: {b.art_words(a.key, depth)}" if depth else a.name
            if depth == len(a.words):
                return now
            if not depth:
                return f"{now}: {b.art_words(a.key, 1)}"
            return f"{now} · {a.words[depth]} at level {rpg.STEPS[depth][0]}" if depth >= b.blood_stage else f"{now} · then {a.words[depth]}"
        n = b.art_points
        rows = [(words(a), lambda a=a: (self.game.teach_beast(b, a.key), self.ask_arts(b))) for a in b.art_choices]
        if b.open_arts:
            rows.append(("Let it follow its instinct, for all points", lambda: (self.game.teach_beast(b), self.ask_arts(b))))
        self.ask(f"The arts of {b.name}", f"{n or 'No'} point{'s' * (n != 1)} to spend. One comes every fourth level. "
                 "The second depth needs a grown beast (level 20), the third an ancient one (level 40).",
                 [("Back", pygame.K_ESCAPE, lambda: self.ask_beast(b))], rows)

    def ask_meal(self, b) -> None:
        """Feed the core. The best essence the beast can take in counts, lower grades may be left out."""
        meal = b.meal(self.game.rpg.members)
        now = f"Core of grade {b.core}: {b.core_words()}." if b.core else "Its core is still raw."
        then = f" Then grade {meal}: {b.core_words(meal)}." if meal else f" {b.hunger}."
        back = ("Back", pygame.K_ESCAPE, lambda: self.ask_beast(b))
        self.ask(f"The core of {b.name}", now + then, [(f"Feed {rpg.CORE_PIECES} {rpg.core_food(meal).name}", pygame.K_RETURN, lambda: (
            self.game.feed_beast(b), self.ask_beast(b))), back] if meal else [back])

    def ask_free(self, b) -> None:
        self.ask(f"Set {b.name} free?", f"{self.beast_words(b)}. It goes back into the wild and does not return.",
                 [("Set free", pygame.K_RETURN, lambda: self.game.set_free(b)), ("Keep it", pygame.K_ESCAPE, lambda: self.ask_beast(b))])

    def ask_companions(self) -> None:
        """At the inn: who stays behind, and who comes along again."""
        g = self.game
        full = len(g.rpg.members) >= PARTY_SIZE
        def words(m) -> str:
            return f"{m.name}, {m.cls.name}, level {m.level}"
        rows = [(f"Fetch {words(m)}", lambda m=m: g.fetch(m)) for m in g.rpg.waiting] if not full else []
        rows += [(f"Let {m.name} rest in the beast pouch", lambda m=m: g.call_back(m)) for m in g.rpg.members if m.is_beast and full]
        rows += [(f"Leave {words(m)} here", lambda m=m: g.leave_behind(m)) for m in g.rpg.members if not m.is_beast]
        self.ask("Companions", "Who stays keeps all they carry, learns nothing meanwhile, and is found again at any inn." + (
            " The party is full." if full and g.rpg.waiting else ""), [("Close", pygame.K_ESCAPE, None)], rows[:9])

    def run_action(self, action: Action) -> None:
        self.log_scroll = 0
        if action.id == "beasts":
            return self.ask_beasts()
        if action.id == "level" and self.game.can_teach and self.game.member is not None and self.game.member.is_beast:
            return self.ask_arts(self.game.member)
        sick = self.game.ailments() if action.id in ("rest", "camp") and not self.game.busy else []
        if sick:
            self.ask("Camp all the same?", " ".join(sick), [("Camp", pygame.K_RETURN, lambda: action.run(self.game)),
                                                            ("Not now", pygame.K_ESCAPE, None)])
        else:
            action.run(self.game)

    def ask_stay(self, room: str) -> None:
        """Take a room. Who comes early may sleep on until morning, and who will not heal hears of it first."""
        g = self.game
        hour, sick = g.wakes_in_the_dark(), g.ailments(room)
        if g.town.inn.price(room, g.rpg) > g.party_gold() or hour is None and not sick:
            g.stay(room)
            return
        words = " ".join(sick)
        leave = ("Not now", pygame.K_ESCAPE, None)
        if hour is None:
            self.ask("Take the room all the same?", words, [("Take it", pygame.K_RETURN, lambda: g.stay(room)), leave])
        else:
            self.ask("How long?", f"Eight hours of sleep end at {hour:02d}:{g.clock.minute:02d}. {words}",
                     [("Until morning", pygame.K_RETURN, lambda: g.stay(room, True)),
                      ("Eight hours", pygame.K_e, lambda: g.stay(room)), leave])

    # ------------------------------------------------------------ input ----
    def click(self, pos) -> None:
        for rect, on_click in reversed(self.hits):
            if rect.collidepoint(pos):
                on_click(pos)
                return

    def sheet_key(self, event: pygame.event.Event) -> bool:
        """Keys of the pack and the spellbook. The arrows alone walk on the map, so there they need Shift; in a fight, in
        town and on the road they are free. True when the key was one of them."""
        g, shift = self.game, bool(event.mod & pygame.KMOD_SHIFT)
        if TABS[self.tab] not in ("Inventory", "Spellbook") or g.creation is not None or g.choosing or g.character is None:
            return False
        free = shift or g.battle is not None or g.town is not None or g.stone is not None or g.journey is not None
        if event.key in (pygame.K_UP, pygame.K_DOWN) and free:
            self.sheet_step(1 if event.key == pygame.K_DOWN else -1)
        elif shift and event.key in (pygame.K_g, pygame.K_d) and TABS[self.tab] == "Inventory" and g.can_sort_packs:
            (self.ask_give if event.key == pygame.K_g else self.ask_leave)()
        else:
            return False
        return True

    def handle(self, event: pygame.event.Event) -> None:
        g = self.game
        if event.type == pygame.QUIT:
            if self.dialog is not None:                   # closed twice: the player means it
                if g.can_pause:
                    self.pause_and_quit()
                self.quit()
            else:
                self.ask_quit()
        elif event.type == pygame.VIDEORESIZE:
            w, h = max(event.w, MIN_SIZE[0]), max(event.h, MIN_SIZE[1])
            if (w, h) != (event.w, event.h):
                self.screen = pygame.display.set_mode((w, h), pygame.RESIZABLE)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self.click(event.pos)
        elif event.type == pygame.MOUSEWHEEL and self.dialog is None:
            pos = pygame.mouse.get_pos()
            if self.rects["log"].collidepoint(pos):
                self.log_scroll += event.y * 2
            elif self.rects["sheet"].collidepoint(pos) and TABS[self.tab] == "Quests":
                self.quest_scroll = max(0, self.quest_scroll - event.y)
            elif self.rects["sheet"].collidepoint(pos) and TABS[self.tab] == "Reputation":
                self.rep_scroll = max(0, self.rep_scroll - event.y * 3)
            elif self.rects["sheet"].collidepoint(pos) and TABS[self.tab] in ("Inventory", "Spellbook"):
                self.sheet_scroll = max(0, self.sheet_scroll - event.y * 3)
            elif g.workshop is not None:
                g.workshop.scroll -= event.y * 3
            elif g.town is not None or g.stone is not None:
                self.shop_scroll = max(0, getattr(self, "shop_scroll", 0) - event.y * (1 if g.town_service in ("quests", "people") or g.hall() else 3))
            elif self.rects["map"].collidepoint(pos) and g.delve is None:
                self.change_zoom(1 if event.y > 0 else -1)
        elif event.type == pygame.KEYDOWN and self.dialog is not None:
            self.dialog_key(event)
        elif event.type == pygame.KEYDOWN and self.sheet_key(event):
            pass
        elif event.type == pygame.KEYDOWN and event.key == pygame.K_F5 and g.creation is None:
            self.save_here()
        elif event.type == pygame.KEYDOWN and event.key == pygame.K_F9:
            self.ask_load()
        elif event.type == pygame.KEYDOWN and event.key == pygame.K_F6:
            self.toggle_retro()
        elif event.type == pygame.KEYDOWN and event.key == pygame.K_n and self.crawling and not g.busy and g.delve_ask is None:
            self.crawl.show_plan = not self.crawl.show_plan
            save.keep_setting("small_plan", self.crawl.show_plan)
        elif event.type == pygame.KEYDOWN and event.key == pygame.K_F8:
            self.toggle_eyes()
        elif event.type == pygame.KEYDOWN and event.key == pygame.K_F7:
            self.toggle_angle()
        elif event.type == pygame.KEYDOWN and event.key == pygame.K_F10:
            self.toggle_ink()
        elif event.type == pygame.KEYDOWN and event.key in (pygame.K_PAGEUP, pygame.K_PAGEDOWN) and self.local is self.iso:
            self.iso.rotate(1 if event.key == pygame.K_PAGEUP else -1)
        elif event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE and g.town is not None:
                g.leave_town()
            elif event.key == pygame.K_ESCAPE and g.stone is not None:
                g.leave_stone()
            elif event.key == pygame.K_ESCAPE and g.workshop is not None:
                g.close_workshop()
            elif event.key == pygame.K_ESCAPE and g.levelup is not None:
                g.close_levelup()
            elif event.key == pygame.K_ESCAPE and g.delve_ask is None:
                self.ask_quit()
            elif g.workshop is not None:
                craftview.key(self, event)
            elif g.town is not None or g.stone is not None:
                if pygame.K_1 <= event.key <= pygame.K_9:
                    self.select_character(event.key - pygame.K_1)
                elif event.key == pygame.K_TAB:
                    self.tab = (self.tab + 1) % len(TABS)
                elif event.key in (pygame.K_c, pygame.K_u):
                    (g.cast if event.key == pygame.K_c else g.use)()
                    self.log_scroll = 0
            elif g.creation is not None:
                self.creation_key(event)
            elif g.choosing:
                if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                    g.settle()
                elif event.key in (pygame.K_TAB, pygame.K_RIGHT, pygame.K_DOWN):
                    g.next_start(-1 if event.mod & pygame.KMOD_SHIFT else 1)
                elif event.key in (pygame.K_LEFT, pygame.K_UP):
                    g.next_start(-1)
                elif event.key == pygame.K_o:
                    self.toggle_zones()
                elif event.key in (pygame.K_PLUS, pygame.K_EQUALS, pygame.K_KP_PLUS, pygame.K_MINUS, pygame.K_KP_MINUS):
                    self.change_zoom(-1 if event.key in (pygame.K_MINUS, pygame.K_KP_MINUS) else 1)
            elif event.key == pygame.K_o and g.mode == "world" and g.delve is None and not g.occupied:
                self.toggle_zones()
            elif g.levelup is not None:
                if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                    g.close_levelup()
                elif event.key == pygame.K_TAB:
                    self.tab = (self.tab + 1) % len(TABS)
            elif g.battle is not None:
                self.battle_key(event)
            elif g.delve_ask is not None and (pygame.K_1 <= event.key <= pygame.K_9 or event.key in (
                    pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_BACKSPACE, pygame.K_ESCAPE)):
                choices = delve_actions(g)                # the last one is Back
                k = event.key - pygame.K_1 if pygame.K_1 <= event.key <= pygame.K_9 else \
                    0 if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER) else len(choices) - 1
                if k < len(choices):
                    self.run_action(choices[k])
            elif event.key in _MOVES:
                self.step(*_MOVES[event.key])
                self.log_scroll = 0
            elif event.key == pygame.K_TAB:
                step = -1 if event.mod & pygame.KMOD_SHIFT else 1
                self.tab = (self.tab + step) % len(TABS)
            elif pygame.K_1 <= event.key <= pygame.K_9:
                self.select_character(event.key - pygame.K_1)
            elif event.key in (pygame.K_PLUS, pygame.K_EQUALS, pygame.K_KP_PLUS):
                self.change_zoom(1)
            elif event.key in (pygame.K_MINUS, pygame.K_KP_MINUS):
                self.change_zoom(-1)
            else:
                name = pygame.key.name(event.key)
                for a in delve_actions(g) if g.delve is not None else road_actions() if g.journey is not None else self.actions:
                    if a.hotkey == name:
                        self.run_action(a)
                        break

    # ------------------------------------------------- creation, level up ----
    def draw_creation(self, rect: pygame.Rect, area: pygame.Rect) -> None:
        c = self.game.creation
        tx = rect.x + 24 + self.text("Create a character", (rect.x + 10, rect.y + 5), "bold", C.ACCENT)
        for label, on in (("Choose", False), ("Roll by fate", True)):
            bw = self.fonts["bold"].size(label)[0] + 20
            self.button(pygame.Rect(tx, rect.y + 3, bw, 24), label, lambda _pos, on=on: c.by_fate(on), active=(c.fate is not None) == on)
            tx += bw + 6
        self.text(f"{len(c.members)} of {PARTY_SIZE} in the party", (rect.right - 10, rect.y + 6), "body", C.DIM, "right")
        x, y, w = area.x + 12, area.y + 10, area.w - 24
        self.text("Name", (x, y + 4), "body", C.DIM)
        field = pygame.Rect(x + 56, y, 200, 26)
        pygame.draw.rect(self.screen, C.BG, field)
        pygame.draw.rect(self.screen, C.ACCENT, field, 1)
        self.text(c.name + "|", (field.x + 6, field.y + 4), "body", C.TEXT, max_width=field.w - 10)
        self.button(pygame.Rect(field.right + 8, y, 80, 26), "Random", lambda _pos: c.rename())
        for k, sex in enumerate(("female", "male")):
            self.button(pygame.Rect(x + w - 180 + k * 92, y, 88, 26), sex.capitalize(),
                        lambda _pos, sex=sex: c.set_sex(sex), active=c.sex == sex)
        y += 40
        if c.fate is not None:
            fateview.draw(self, area, y)
            return
        col_r, col_c = int(w * 0.37), int(w * 0.29)
        xc, xa = x + col_r + 6, x + col_r + col_c + 14
        self.text("People", (x, y), "bold", C.ACCENT)
        self.text("Profession", (xc, y), "bold", C.ACCENT)
        self.text("Attributes", (xa, y), "bold", C.ACCENT)
        y += 24
        rh = min(24, (area.bottom - y - 8) // len(rpg.CLASSES))
        half = col_r // 2

        def choices(items, x, y, chosen, choose, wide=half - 4, font="body") -> int:
            for k, (key, name) in enumerate(items):
                row = pygame.Rect(x, y + k * rh, wide, rh - 2)
                self.list_row(row, key == chosen, lambda _pos, key=key: choose(key))
                self.text(name, (row.x + 6, row.y + (2 if font == "body" else 4)), font, C.TEXT, max_width=row.w - 8)
            return y + len(items) * rh

        yr = choices([(r, folk(r).title()) for r in rpg.PLAYABLE], x, y, c.race, c.set_race)
        if c.trains:
            free = not (c.blood or c.element)             # nothing stands in the second column
            wide = half + 60 if free else half - 4
            self.text("Body training" if free else "Training", (x, yr + 4), "bold", C.ACCENT, max_width=wide)
            choices([(t.key, t.name) for t in rpg.TECHNIQUES], x, yr + rh, c.technique, c.set_technique, wide, "body" if free else "small")
        if c.blood:
            self.text("Bloodline", (x + half, y - 24), "bold", C.ACCENT)
            choices([(b.key, b.name) for b in rpg.BLOODLINES], x + half, y, c.blood, c.set_blood)
        elif c.element:
            self.text("Strong root", (x + half, y - 24), "bold", C.ACCENT)
            choices([(e, rpg.ELEMENT_BY_KEY[e].name) for e in c.roots], x + half, y, c.element, c.set_element)
        yr = y + len(rpg.CLASSES) * rh + 8
        for label, words in c.explain():
            self.text(label, (x, yr), "small", C.ACCENT)
            yr = self.paragraph(words, x + 66, yr, xa - x - 76, "small", C.TEXT) + 2
        ok = c.eligible()
        for k, cls in enumerate(rpg.CLASSES):
            row = pygame.Rect(xc, y + k * rh, col_c, rh - 2)
            self.list_row(row, cls.key == c.cls, lambda _pos, key=cls.key: c.set_class(key))
            self.text(cls.name, (row.x + 6, row.y + 2), "body", C.TEXT if cls.key in ok else C.FAINT, max_width=row.w - 26)
            self.text(str(c.needed(cls.key)), (row.right - 6, row.y + 2), "body", C.DIM if cls.key in ok else C.FAINT, "right")
        wa = area.right - 12 - xa
        self.text(f"Bonus points: {c.bonus}", (xa, y), "body", C.TEXT)
        self.text(f"left: {c.remaining}", (xa + wa, y), "body", C.ACCENT if c.remaining else C.DIM, "right")
        ya = y + 28
        for attr in ALLOCATABLE:
            self.text(ATTRIBUTE_NAMES[attr], (xa, ya + 3), "body", C.DIM, max_width=wa - 94)
            self.button(pygame.Rect(xa + wa - 96, ya, 26, 24), "−", lambda _pos, attr=attr: c.add(attr, -1),
                        dim=c.extra.get(attr, 0) <= 0)
            self.text(str(c.value(attr)), (xa + wa - 48, ya + 3), "bold",
                      C.ACCENT if c.value(attr) > c.base(attr) else C.TEXT, "center")
            self.button(pygame.Rect(xa + wa - 26, ya, 26, 24), "+", lambda _pos, attr=attr: c.add(attr, 1),
                        dim=c.remaining <= 0)
            ya += 28
        self.text("Karma is rolled.", (xa, ya + 2), "small", C.DIM)
        ya = self.paragraph(PEOPLES[c.race][1], xa, ya + 24, wa, "small", C.TEXT) - 16
        cls = rpg.CLASS_BY_KEY[c.cls]
        needs = ", ".join(f"{ATTRIBUTE_NAMES[a]} {v}" for a, v in cls.requirements.items()) or "nothing"
        ya = self.paragraph(f"{cls.name} needs {needs}.", xa, ya + 24, wa, "small", C.DIM)
        books = ", ".join(rpg.BOOK_NAMES[b] for b in cls.spellbooks) or "no spells"
        self.paragraph(f"Hit die {cls.hit_die}, {books}. The number beside a profession is the bonus it costs this race. "
                       "Points left over go to its main attributes.", xa, ya + 4, wa, "small", C.DIM)

    def draw_creation_actions(self, rect: pygame.Rect) -> None:
        g, c = self.game, self.game.creation
        self.panel(rect)
        inner = rect.inflate(-20, -20)
        self.text(c.message, (inner.x, inner.y), "body", C.TEXT, max_width=inner.w)
        if c.fate is not None:
            fateview.draw_actions(self, inner)
            return
        buttons = (("Roll bonus", "F2", c.reroll, False), ("Create", "ENTER", self.creation_create, c.full),
                   ("Companions", "F3", c.fill, c.full), ("Dismiss", "F4", self.creation_dismiss, not c.members), ("Begin", "F5", g.begin_adventure, not c.members))
        bw = (inner.w - 24) // 5
        for k, (label, key, run, dim) in enumerate(buttons):
            self.button(pygame.Rect(inner.x + k * (bw + 6), inner.y + 30, bw, 52), label, lambda _pos, run=run: run(),
                        hint=key, dim=dim)
        self.text(c.advice, (inner.x, inner.y + 92), "small", C.TEXT, max_width=inner.w)
        self.text("Type to change the name. Companions fills empty places, Dismiss removes one. F1: let fate roll the character.",
                  (inner.x, inner.y + 110), "small", C.DIM, max_width=inner.w)

    def creation_create(self) -> None:
        c = self.game.creation
        made = c.create()
        if made is not None:
            self.game.active = c.members.index(made)

    def creation_dismiss(self) -> None:
        self.game.creation.dismiss(self.game.active)
        self.game.refresh()

    def creation_key(self, event: pygame.event.Event) -> None:
        c = self.game.creation
        if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            self.creation_create()
        elif event.key == pygame.K_F1:
            c.by_fate(c.fate is None)
        elif c.fate is not None and fateview.key(self, event):
            pass
        elif event.key == pygame.K_F2:
            c.reroll()
        elif event.key == pygame.K_F3:
            c.fill()
        elif event.key == pygame.K_F4:
            self.creation_dismiss()
        elif event.key == pygame.K_F5:
            self.game.begin_adventure()
        elif event.key == pygame.K_TAB:
            self.tab = (self.tab + 1) % len(TABS)
        elif event.key == pygame.K_BACKSPACE:
            c.type_name(c.name[:-1])
        elif getattr(event, "unicode", "") and event.unicode.isprintable() and len(c.name) < 16:
            c.type_name(c.name + event.unicode)

    def draw_town(self, rect: pygame.Rect, area: pygame.Rect) -> None:
        g, town = self.game, self.game.town
        clock_w = self.text(g.clock_label(), (rect.right - 10, rect.y + 6), "body", C.DIM, "right")
        self.text(town.name, (rect.x + 10, rect.y + 5), "bold", C.ACCENT, max_width=rect.w - clock_w - 40)
        x, y = area.x + 12, area.y + 10
        side = 190
        self.text("In town", (x, y), "bold", C.ACCENT)
        yy = y + 24
        stone, keep = g.stone_here(), g.keep
        places = ([("keep", "The walls", {"warned": "A host is coming", "siege": "Under attack", "fallen": "Fallen"}.get(
            keep["state"], f"Standing {keep['standing']}: {keep['word']}"))] if keep else []) + [("inn", town.inn.name, "Inn"), ("quests", "Mission hall", "Work and rewards")]
        watch = None if keep else g.guards.report(town.settlement)
        if watch:
            places.insert(0, ("guards", "Town guard", f"Reputation {watch['standing']}"))
        for key in g.town_halls():
            f = FACTION_BY_KEY[key]
            places.append(("hall:" + key, f.name, g.reputation.title(key) or f.kind.capitalize()))
        due = {g.desk(q) for q in g.quests.due(town.settlement, g.rpg)}      # where a reward waits
        if g.callers() or "people" in due:
            places.append(("people", "People", "Somebody needs help"))
        places += [(sh.id, sh.name, sh.quarter[:1].upper() + sh.quarter[1:] or sh.kind_name) for sh in town.shops]
        if town.temple:
            places.append(("temple", town.temple.name[:1].upper() + town.temple.name[1:], "Temple"))
        if town.school:
            places.append(("school", town.school.name[:1].upper() + town.school.name[1:], "Trainers"))
        if stone is not None:
            places.append(("stone", "Array Stone", "Save the game, travel"))
        step = min(40, (area.bottom - yy - 4) // len(places))              # a city has many, a small window little room
        for key, name, what in places:
            row = pygame.Rect(x, yy, side, step - 2)
            self.list_row(row, key == g.town_service, lambda _pos, key=key: self.open_service(key))
            name = name.removeprefix("The ") if key in ("temple", "school") else name       # the name of the town has to fit in
            self.text(name, (row.x + 6, row.y + step // 20), "body", C.ACCENT if key in due else C.TEXT, max_width=side - 10)
            self.text("A reward is waiting" if key in due else what, (row.x + 6, row.y + step // 2), "small", C.DIM)
            yy += step
        x2, w2 = x + side + 16, area.right - 12 - (x + side + 16)
        if keep and (g.town_service == "keep" or keep["refusal"] and g.town_service != "stone"):
            self.draw_keep(keep, pygame.Rect(x2, y, w2, area.bottom - y - 10))
            return
        if g.hall():
            self.draw_hall(pygame.Rect(x2, y, w2, area.bottom - y - 10))
            return
        door = g.town_shop() or getattr(town, g.town_service, None) if g.town_service not in ("quests", "people", "stone", "guards") else None
        if watch and (g.town_service == "guards" or door is not None and g.reputation.refusal(door)):
            if door is not None and g.reputation.in_quarter(door):
                self.paragraph(g.reputation.refusal(door), x2, y, w2, "body", C.GRIM)
                return
            self.draw_guards(watch, pygame.Rect(x2, y, w2, area.bottom - y - 10))
            return
        if g.town_service == "inn":
            self.text(town.inn.name, (x2, y), "bold", C.ACCENT)
            self.text(f"Host: {town.inn.keeper}", (x2 + w2, y), "body", C.DIM, "right")
            yy = y + 28
            for room in town.inn.listing(g.rpg):
                row = pygame.Rect(x2, yy, w2, 62)
                self.list_row(row, False, lambda _pos, key=room["key"]: self.ask_stay(key))
                self.text(room["name"], (row.x + 6, row.y + 3), "bold", C.TEXT if room["affordable"] else C.DIM)
                self.text(f"{room['price']} gold" if room["price"] else "free", (row.right - 6, row.y + 3), "body",
                          C.ACCENT if room["affordable"] else C.DEAR, "right")
                self.paragraph(room["description"], row.x + 6, row.y + 22, w2 - 12, "small", C.DIM)
                yy += 66
            row = pygame.Rect(x2, yy, w2, 42)
            self.list_row(row, False, lambda _pos: self.ask_companions())
            self.text("Companions", (row.x + 6, row.y + 3), "bold", C.TEXT)
            who = [m.name for m in g.rpg.waiting]
            self.text(f"Waiting here: {', '.join(who)}." if who else "Leave a hero here, for example to make room for a spirit beast.",
                      (row.x + 6, row.y + 22), "small", C.DIM, max_width=w2 - 12)
            yy += 46
            self.paragraph("A night here is safe and needs no supplies. Outside, Camp (R) uses one portion per head, heals little and may be ambushed. General stores sell supplies.",
                                x2, yy + 6, w2, "small", C.DIM)
            return
        if g.town_service == "temple":
            self.text("Raising the dead", (x2, y), "bold", C.ACCENT)
            self.text(f"Party: {g.party_gold()} gold", (x2 + w2, y), "body", C.DIM, "right")
            yy = y + 28
            rows = town.temple.listing(g.rpg)
            for r in rows:
                row = pygame.Rect(x2, yy, w2, 42)
                self.list_row(row, False, lambda _pos, i=r["index"]: g.raise_dead(i))
                self.text(r["name"], (row.x + 6, row.y + 3), "bold", C.TEXT if r["affordable"] else C.DIM, max_width=w2 - 110)
                price = f"{r['price']} gold" if r["price"] or not r["charity"] else "free"
                self.text(price, (row.right - 6, row.y + 3), "body", C.ACCENT if r["affordable"] else C.DEAR, "right")
                self.text(f"level {r['level']}, fallen", (row.x + 6, row.y + 22), "small", C.DIM)
                if r["charity"]:
                    self.text(f"for all you have, instead of {r['full_price']}", (row.right - 6, row.y + 22), "small", C.DIM, "right")
                yy += 44
            yy = self.paragraph("The whole party pays. The raised wake with half their hit points." if rows else
                                f"Nobody in the party has fallen. {town.temple.terms}",
                                x2, yy + 6, w2, "small", C.DIM)
            self.draw_shrine(x2, yy + 14, w2, area.bottom)
            return
        if g.town_service == "school":
            self.text(f"Lessons for {g.character.name}", (x2, y), "bold", C.ACCENT)
            self.text(f"Party: {g.party_gold()} gold", (x2 + w2, y), "body", C.DIM, "right")
            yy = y + 28
            rows = town.school.listing(g.rpg, g.member)
            rh = min(42, max(36, (area.bottom - yy - 60) // max(1, len(rows))))
            for r in rows:
                row = pygame.Rect(x2, yy, w2, rh - 2)
                ready = r["obstacle"] is None and r["affordable"]
                self.list_row(row, False, lambda _pos, key=r["key"]: g.lesson(key))
                self.text(r["name"], (row.x + 6, row.y + 1), "bold", C.TEXT if ready else C.DIM, max_width=w2 - 110)
                self.text(f"{r['price']} gold", (row.right - 6, row.y + 1), "body",
                          C.ACCENT if r["affordable"] else C.DEAR, "right")
                self.text(r["obstacle"] or f"{r['tier']}, {r['points']} skill points", (row.x + 6, row.y + 18), "small", C.DIM)
                yy += rh
            self.paragraph("A master opens the Grandmaster tier of a full skill, from level 12 on. Keys 1 to 6 choose the pupil.",
                           x2, yy + 4, w2, "small", C.DIM)
            return
        if g.town_service in ("quests", "people"):
            self.draw_board(town, g.town_service == "people", pygame.Rect(x2, y, w2, area.bottom - y - 10))
            return
        if g.town_service == "stone" and stone is not None:
            self.draw_stone(stone, pygame.Rect(x2, y, w2, area.bottom - y - 10))
            return
        shop = g.town_shop()
        self.text(shop.name, (x2, y), "bold", C.ACCENT, max_width=w2 - 170)
        for k, label in enumerate(("Buy", "Sell")):
            self.button(pygame.Rect(x2 + w2 - 164 + k * 84, y - 4, 80, 26), label,
                        lambda _pos, k=k: setattr(g, "town_selling", bool(k)), active=g.town_selling == bool(k))
        yy = y + 30
        if shop.quarter:
            yy = self.paragraph(g.quarter_line(town.settlement), x2, yy - 2, w2, "small", C.DIM) + 6
        rows = shop.buying(g.member, g.rpg) if g.town_selling else g.shelf()
        if not rows:
            self.text(f"{g.character.name} carries nothing this shop wants." if g.town_selling else "The shelves are empty.",
                      (x2, yy), "body", C.DIM)
        rh = 22
        fit = max(1, (area.bottom - yy - 8) // rh)
        self.shop_scroll = max(0, min(getattr(self, "shop_scroll", 0), len(rows) - fit))
        dear = max([54] + [self.fonts["body"].size(f"{r['price']} g")[0] + 14 for r in rows if not g.town_selling])      # width of the prices
        for r in rows[self.shop_scroll:self.shop_scroll + fit]:
            row = pygame.Rect(x2, yy, w2, rh - 1)
            self.list_row(row, False, lambda _pos, r=r: self.ask_bag(r) if r["kind"] == "bag" and not g.town_selling else g.trade(r["key"]))
            if self.retro:
                self.icon(art.item(r["key"], r["kind"], r["name"], 20), row.x + 4, row.y)
                row = pygame.Rect(row.x + 24, row.y, row.w - 24, row.h)
            if g.town_selling:
                self.text(r["name"] + (" (self-made)" if r["made"] else ""), (row.x + 6, row.y + 2), "body", C.TEXT, max_width=w2 - 150)
                self.text(f"x{r['held']}", (row.right - 90, row.y + 2), "body", C.DIM, "right")
                self.text(f"{r['offer']} g", (row.right - 6, row.y + 2), "body", C.ACCENT, "right")
            else:
                ok = r["affordable"] and r["usable"]
                name = r["name"] + (f" x{r['pieces']}" if r["pieces"] > 1 else "") + (" (used)" if r["second_hand"] else "")
                self.text(name, (row.x + 6, row.y + 2), "body", C.TEXT if ok else C.DIM, max_width=w2 - 136 - dear)
                self.text(KIND_WORDS.get(r["kind"], r["kind"]) if r["usable"] else "cannot use", (row.right - 56 - dear, row.y + 2), "small", C.DIM, "right")
                self.text(f"{r['stock']} left", (row.right - 6 - dear, row.y + 4), "small", C.DIM, "right")
                self.text(f"{r['price']} g", (row.right - 6, row.y + 2), "body", C.ACCENT if r["affordable"] else C.DEAR,
                          "right")
            yy += rh

    def ask_bag(self, row: dict) -> None:
        """A bag costs a fortune: say what it does before the gold is gone."""
        g, it = self.game, rpg.ITEM_BY_KEY[row["key"]]
        used = len(g.character.space["bags"])
        self.ask(f"Buy the {it.name}?", f"{it.description[:1].upper()}{it.description[1:]}. It costs {row['price']} gold, the party has {g.party_gold()}. "
                 f"{g.character.name} uses {used} of {g.character.space['bags_most']} bags.",
                 [("Buy it", pygame.K_RETURN, lambda: g.trade(it.key)), ("Not now", pygame.K_ESCAPE, None)])

    def open_service(self, key: str) -> None:
        self.shop_scroll = 0
        if key == "stone":
            self.game.open_stone()
        else:
            self.game.town_service = key

    def draw_hall(self, r: pygame.Rect) -> None:
        """The hall of a sect or an organization: what it thinks of the party, what a member gets, and its work."""
        g, rep, key = self.game, self.game.reputation, self.game.hall()
        f, rank, small = FACTION_BY_KEY[key], rep.rank(key), self.fonts["small"].get_linesize()
        used = self.standing_text(rep.faction(key), r.right, r.y)
        self.text(f.name, (r.x, r.y), "bold", C.ACCENT, max_width=r.w - used - 12)
        y = self.paragraph(f"{f.text} {a(f.kind).capitalize()} of the {'half people' if f.people == 'half' else people_name(f.people)}."
                           + (f" Rival: {FACTION_BY_KEY[f.rival].called}." if f.rival else ""), r.x, r.y + 24, r.w, "small", C.DIM) + 4
        why, wage = rep.obstacle(key), rep.wage(key)
        if rank:
            nxt = rep.rules.ranks[rank] if rank < len(rep.rules.ranks) else None
            text = f"{rep.title(key)}: {rep.benefit(key)}." + (
                f" Next rank, {RANKS[f.kind][rank]}, at a standing of {nxt[0]} and party level {nxt[1]}." if nxt else " There is no higher rank.")
        else:
            text = f"Members: {rep.benefit(key)}, more with every rank, and a weekly wage. {why or 'The party may join.'}"
        y = self.paragraph(text, r.x, y, r.w, "small", C.TEXT) + 4
        if rank or why is None:
            self.button(pygame.Rect(r.x, y, 150, 26), f"Wage: {wage} gold" if rank else "Join", lambda _pos: g.join_faction(), dim=bool(rank and not wage))
            if rank:
                self.button(pygame.Rect(r.x + 158, y, 80, 26), "Leave", lambda _pos: self.ask(
                    f"Leave {f.called}?", f"The benefits end, and the standing there falls by {-rep.rules.left}.",
                    [("Leave", pygame.K_l, g.leave_faction), ("Stay", pygame.K_s, None)]))
            y += 32
        self.draw_board(g.town, False, pygame.Rect(r.x, y + 2, r.w, r.bottom - y - 2))

    def draw_board(self, town, people: bool, r: pygame.Rect) -> None:
        """The quest board, the people who need help or the work of a hall: rewards to collect first, then the notices. A click takes one."""
        g = self.game
        self.text("Work" if g.hall() else f"People of {town.name}" if people else f"Mission hall of {town.name}", (r.x, r.y), "bold", C.ACCENT, max_width=r.w - 90)
        self.text(f"{len(g.quests.open)} taken", (r.right, r.y), "body", C.DIM, "right")
        rows = [(q, True) for q in g.quests.due(town.settlement, g.rpg) if g.desk(q) == g.town_service] \
            + [(q, False) for q in (g.hall_work() if g.hall() else g.callers() if people else g.notices())]
        y = r.y + 26
        if not rows:
            y = self.paragraph("Nobody needs help just now." if people else "Nothing hangs here today.", r.x, y, r.w, "body", C.DIM)
        small, level = self.fonts["small"].get_linesize(), g.party_level()
        self.shop_scroll = max(0, min(getattr(self, "shop_scroll", 0), len(rows) - 1))
        left = 0
        for k, (q, due) in enumerate(rows[self.shop_scroll:]):
            lines = [] if due else self.wrap(f"{q.person}: {q.text}" if people else q.text, r.w - 12, "small")
            row = pygame.Rect(r.x, y, r.w, 25 + small * (len(lines) + 1))
            if row.bottom > r.bottom - small and k:
                left = len(rows) - self.shop_scroll - k
                break
            self.list_row(row, due, lambda _pos, q=q, due=due: (g.claim_quest if due else g.take_quest)(q.id))
            self.text(q.title, (row.x + 6, row.y + 3), "bold", C.ACCENT if due else C.TEXT, max_width=r.w - 90)
            if due:
                self.text("collect", (row.right - 6, row.y + 3), "body", C.ACCENT, "right")
            else:
                self.text(f"level {q.level}", (row.right - 6, row.y + 3), "body", C.DIM if q.level <= level + 2 else C.WARN, "right")
            for i, line in enumerate(lines):
                self.text(line, (row.x + 6, row.y + 22 + i * small), "small", C.DIM)
            self.text(g.quests.reward(q, g.rpg), (row.x + 6, row.bottom - small - 2), "small", C.ACCENT, max_width=r.w - 12)
            y = row.bottom + 4
        days = g.quests.days_left
        self.text(f"{left} more, turn the mouse wheel." if left else "" if people else f"New notices in {days} day{'s' if days != 1 else ''}.",
                  (r.x, min(y, r.bottom - small)), "small", C.DIM)

    def draw_keep(self, keep: dict, r: pygame.Rect) -> None:
        """The yard of a stronghold: how things stand, what the party owes, and the way onto the walls."""
        g, red = self.game, C.GRIM
        self.text(f"Danger zone {keep['danger']}", (r.x, r.y), "bold", C.ACCENT, max_width=r.w - 150)
        self.text(f"Standing {keep['standing']}, {keep['word']}", (r.right, r.y), "body", red if keep["standing"] < 0 else C.TEXT, "right")
        y = self.paragraph(keep["text"], r.x, r.y + 28, r.w, "body", C.TEXT if keep["state"] == "calm" else red) + 6
        if keep["duty"]:
            y = self.paragraph(keep["duty"], r.x, y, r.w, "body", C.ACCENT if keep["bound"] else C.TEXT) + 6
        if keep["refusal"] and not keep["can_fight"]:
            y = self.paragraph(keep["refusal"], r.x, y, r.w, "body", red) + 6
        if keep["can_fight"]:
            label = "Storm the gate" if keep["state"] == "fallen" else "Meet the wave"
            self.button(pygame.Rect(r.x, y, 180, 44), label, lambda _pos: g.defend(), hint=f"wave {keep['beaten'] + 1} of {keep['waves']}")
            below = self.paragraph("Between two waves the healers patch the party up, and it can leave this screen to cast and to use pills. "
                           "The next wave does not wait for a night's sleep.", r.x + 192, y + 2, r.w - 192, "small", C.DIM)
            y = max(y + 52, below + 8)
        self.paragraph(f"A host comes in {keep['waves']} waves with monsters up to level {keep['top']} and a warlord at the end. Recommended from level "
                       f"{keep['recommended']}. A defence pays {keep['reward']} gold and raises the standing. A broken promise lowers it, and at "
                       f"{g.keeps.rules.closed} the gates stay closed. From {g.keeps.rules.honoured} on the beds are free. "
                       "Every pack beaten nearby delays the next host.", r.x, y, r.w, "small", C.DIM)

    def draw_guards(self, watch: dict, r: pygame.Rect) -> None:
        """Who keeps watch over a town, and what it thinks of the party."""
        rules, red = self.game.guards.rules, C.GRIM
        self.text("Town guard", (r.x, r.y), "bold", C.ACCENT, max_width=r.w - 190)
        self.text(f"Reputation {watch['standing']}, {watch['word']}", (r.right, r.y), "body", red if watch["standing"] < 0 else C.TEXT, "right")
        y = self.paragraph(watch["text"], r.x, r.y + 28, r.w, "body", C.TEXT if watch["guards"] else red) + 6
        if watch["guards"] < watch["full"]:
            y = self.paragraph(f"{watch['full'] - watch['guards']} of {watch['full']} have fallen and are still to be replaced.", r.x, y, r.w, "body", red) + 6
        if watch["refusal"]:
            y = self.paragraph(watch["refusal"], r.x, y, r.w, "body", red) + 6
        site, rep = self.game.town.settlement, self.game.reputation
        race = self.game.world.sites[site].race
        if race:
            regard, deeds = round(rep.regard_in(site)), round(self.game.guards.deeds(site))
            (buy, _), who = rep.factors(watch["standing"]), people_name(people_of(race))
            pct = round((buy - 1) * 100)
            y = self.paragraph(f"{who}: {regard:+d} for what they think of the party. Deeds for this place: {deeds:+d}. "
                               + (f"Prices here are {abs(pct)} % {'higher' if pct > 0 else 'lower'}." if pct else "Prices here are ordinary."),
                               r.x, y, r.w, "body", C.TEXT) + 6
        self.paragraph(f"The guards attack monsters that follow the party into town, one squad of {rules.squad} after the other. Every guard who dies or is "
                       f"badly wounded lowers the reputation of the party. At {rules.closed} only the mission hall and the array stone are left to it. "
                       "Quests done for the town raise it, please its people and may annoy their foes. A bad name fades with time.", r.x, y, r.w, "small", C.DIM)

    def draw_stone(self, stone, r: pygame.Rect) -> None:
        """A waystone: save the game, or pick where to go."""
        g = self.game
        self.text(stone.name, (r.x, r.y), "bold", C.ACCENT, max_width=r.w - 150)
        self.text(f"Party: {g.party_gold()} gold", (r.right, r.y), "body", C.DIM, "right")
        self.button(pygame.Rect(r.x, r.y + 28, 150, 44), "Save game", lambda _pos: self.save_here(), hint="F5")
        self.paragraph("The game is saved at array stones only. Every settlement and every dungeon from danger 4 on has one, and a few stand in the wild.",
                       r.x + 162, r.y + 32, r.w - 162, "small", C.DIM)
        y = r.y + 88
        self.text("Travel to", (r.x, y), "bold", C.ACCENT)
        y += 24
        rows = g.stone_rows()
        if not rows:
            self.paragraph("No other stone answers yet. Touch one on your way, and you can come back to it from any other.",
                           r.x, y, r.w, "body", C.DIM)
            return
        fit = max(1, (r.bottom - y - 44) // 44)
        self.shop_scroll = max(0, min(getattr(self, "shop_scroll", 0), len(rows) - fit))
        for d in rows[self.shop_scroll:self.shop_scroll + fit]:
            row = pygame.Rect(r.x, y, r.w, 42)
            self.list_row(row, False, lambda _pos, to=d["id"]: g.leap(to))
            self.text(d["name"], (row.x + 6, row.y + 3), "bold", C.TEXT if d["affordable"] else C.DIM, max_width=r.w - 110)
            self.text(f"{d['toll']} gold", (row.right - 6, row.y + 3), "body", C.ACCENT if d["affordable"] else C.DEAR, "right")
            what = f"dungeon in danger zone {d['danger']}" if d["danger"] else g.biome_name(d["tile"]) if d["wild"] else g.world.sites[int(d["id"][1:])].kind
            self.text(f"{nice(what)}, {count(round(d['distance']), 'tile')} away" + ("" if d["known"] else ", known in this city only, double toll"),
                      (row.x + 6, row.y + 22), "small", C.DIM, max_width=r.w - 12)
            y += 44
        more = len(rows) - fit
        self.paragraph("The toll pays for the whole party, and the journey takes ten minutes." + (
            " Turn the mouse wheel for more stones." if more > 0 else ""), r.x, y + 6, r.w, "small", C.DIM)

    def draw_shrine(self, x: int, y: int, w: int, bottom: int) -> None:
        """The part of a temple where the active member finds or changes the Dao."""
        g, c, m = self.game, self.game.character, self.game.member
        self.text(f"The Dao of {c.name}", (x, y), "bold", C.ACCENT)
        y += 24
        rows = [("path", p.key, f"Path of {p.name}", ", ".join(rpg.SKILL_BY_KEY[s].name for s in p.skills),
                 rpg.HIGHER_BY_PAIR.get((m.element, p.key))) for p in m.path_options()]
        if c.element is None or not rows:
            self.paragraph("The shrine is silent. An element is chosen at level 4, on the level-up screen, and a path "
                           "here from level 8 on.", x, y, w, "small", C.DIM)
            return
        if c.path is not None:
            rows += [("element", e.key, f"Dao of {e.name}", e.text, rpg.HIGHER_BY_PAIR.get((e.key, m.path)))
                     for e in m.element_options()]
            y = self.paragraph(f"{c.element} and {c.path}. Turning to another path or element costs {rpg.CHANGE_PRICE} skill "
                               f"points; {c.name} has {c.skill_points}.", x, y, w, "small", C.DIM) + 4
        else:
            y = self.paragraph("The skills of a path cost a fifth less and grow half again as fast.", x, y, w, "small", C.DIM) + 4
        if c.higher_hint:
            y = self.paragraph(c.higher_hint, x, y, w, "small", C.ACCENT) + 4
        rh = max(20, min(38, (bottom - y - 6) // len(rows)))
        for kind, key, name, text, higher in rows:
            row = pygame.Rect(x, y, w, rh - 2)
            self.list_row(row, False, lambda _pos, kind=kind, key=key: g.follow(kind, key))
            self.text(name, (row.x + 6, row.y + 1), "body", C.TEXT if c.path is None or c.skill_points >= rpg.CHANGE_PRICE else C.DIM)
            if rh >= 36:
                self.text(text, (row.x + 6, row.y + 18), "small", C.DIM, max_width=w - 12)
                if higher:
                    self.text(f"can become {higher.name}", (row.right - 6, row.y + 2), "small", C.ACCENT, "right")
            else:
                text = f"{higher.name}. {text}" if higher else text
                self.text(text, (row.x + 170, row.y + 3), "small", C.DIM, max_width=w - 176)
            y += rh

    def draw_levelup(self, rect: pygame.Rect, area: pygame.Rect) -> None:
        g = self.game
        c, m = g.character, g.member
        gained = g.levelup[1]
        self.text(f"{c.name} reaches level {c.level}" if gained else f"{c.name}: points to spend", (rect.x + 10, rect.y + 5),
                  "bold", C.ACCENT)
        x, y, w = area.x + 12, area.y + 10, area.w - 24
        if gained:
            parts = [f"{gained.hp:+d} hit points"] + [f"{ATTRIBUTE_NAMES[a]} {v:+d}" for a, v in gained.attributes.items()]
            y = self.paragraph("This level: " + ", ".join(parts) + ".", x, y, w) + 6
        half = (w - 20) // 2
        self.text("Skills", (x, y), "bold", C.ACCENT)
        self.text(count(c.skill_points, "point"), (x + half, y), "body", C.ACCENT if c.skill_points else C.DIM, "right")
        x2 = x + half + 20
        choice = next((s for s in c.skills if s.branch_options), None)
        if choice is not None:                          # comes first, the new spells wait below
            self.text(f"{choice.name}: choose a version", (x2, y), "bold", C.ACCENT)
            y2 = y + 24
            for b in choice.branch_options:
                lines = self.wrap(b["text"].capitalize() + ".", half - 16, "small")
                row = pygame.Rect(x2, y2, half, 24 + 16 * len(lines))
                self.list_row(row, False, lambda _pos, key=b["key"]: g.choose_branch(key))
                self.text(b["name"], (row.x + 8, row.y + 2), "body", C.ACCENT)
                self.paragraph(b["text"].capitalize() + ".", row.x + 8, row.y + 22, half - 16, "small", C.TEXT)
                y2 = row.bottom + 6
            self.text("The other version stays closed.", (x2, y2), "small", C.DIM)
        elif c.element_waits:
            self.text("Choose an elementary Dao", (x2, y), "bold", C.ACCENT)
            y2 = self.paragraph("With a path (level 8): the higher Dao",
                                x2, y + 20, half, "small", C.DIM) + 1
            paths = {p.key: p.name for p in rpg.PATHS}
            for e in m.element_options():
                pairs = [f"{paths[h.path]}: {h.name}" for h in m.higher_options(e.key)]
                name = e.name + (" (strong: double)" if e.key == m.strong_root else " (weak: slow)" if e.key in m.roots[1:] else "")
                lines = [(line, C.ACCENT) for line in self.wrap(", ".join(pairs), half - 16, "small")] if pairs else []
                beside = self.fonts["body"].size(name)[0] + self.fonts["small"].size(e.text)[0] + 24 <= half
                if not beside:
                    lines.insert(0, (e.text, C.TEXT))
                row = pygame.Rect(x2, y2, half, 19 + 14 * len(lines))
                self.list_row(row, False, lambda _pos, key=e.key: g.follow("element", key))
                self.text(name, (row.x + 8, row.y), "body", C.TEXT)
                if beside:
                    self.text(e.text, (row.right - 6, row.y + 2), "small", C.TEXT, "right")
                for i, (line, colour) in enumerate(lines):
                    self.text(line, (row.x + 8, row.y + 17 + 14 * i), "small", colour, max_width=half - 12)
                y2 = row.bottom + 2
            self.elements_end = y2
        else:
            y_spells = self.draw_body_step(x2, y, half)
            self.text("New spells", (x2, y_spells), "bold", C.ACCENT)
            self.text(count(c.spell_picks, "pick"), (x2 + half, y_spells), "body", C.ACCENT if c.spell_picks else C.DIM, "right")
        y += 24
        # skills that grow by use only and were never used have nothing to decide here
        skills = [s for s in c.skills if s.trainable and (s.value or s.by_study)]
        rh = max(16, min(24, (area.bottom - y - 8) // max(1, len(skills))))
        font = "body" if rh >= 20 else "small"
        for k, s in enumerate(skills):
            row = pygame.Rect(x, y + k * rh, half, rh - 2)
            opens = s.obstacle is None and s.next_tier
            studies = c.skill_points > 0 and s.studied
            if opens or studies:
                self.list_row(row, False, lambda _pos, key=s.key: g.train(key))
            note = f"{s.next_tier}: {s.next_price}" if opens else "study: 1" if studies \
                else "by use" if s.value < s.cap and not s.by_study \
                else s.obstacle if s.next_tier and s.value >= s.cap else ""
            self.text(s.name, (row.x + 6, row.y + 1), font, C.TEXT, max_width=half - 184)
            self.text(f"{s.value} / {s.cap}", (row.right - 120, row.y + 1), font, C.TEXT, "right")
            self.text(note, (row.right - 6, row.y + 1), font if opens or studies else "small",
                      C.ACCENT if opens or studies else C.DIM, "right", max_width=110)
        waiting = [s for s in skills if s.obstacle in ("needs a trainer", "needs a trial")]
        yy = y + len(skills) * rh + 6
        for s in waiting[:max(0, (area.bottom - yy) // 34)]:
            hint = f"a master lives in {g.trainer_hint(s.key)}" if s.obstacle == "needs a trainer" else g.trial_hint(s.key)
            yy = self.paragraph(f"{s.name}: {hint}.", x + 6, yy, half - 6, "small", C.ACCENT) + 2
        if choice is not None or c.element_waits:
            return
        y = y_spells + 24
        spells = m.learnable_spells()
        if not spells:
            self.paragraph("Nothing new to learn at this level." if not c.spell_picks else "No spell is within reach yet.",
                           x2, y, half, "body", C.DIM)
        for k, sp in enumerate(spells[: max(1, (area.bottom - y - 8) // 40)]):
            row = pygame.Rect(x2, y + k * 40, half, 38)
            if c.spell_picks:
                self.list_row(row, False, lambda _pos, key=sp.key: g.learn(key))
            pygame.draw.rect(self.screen, C.REALM[sp.realm.capitalize()], (row.x + 4, row.y + 5, 8, 10))
            self.text(sp.name, (row.x + 18, row.y + 1), "body", C.TEXT if c.spell_picks else C.DIM, max_width=half - 110)
            self.text(f"level {sp.level}, {sp.cost} pts", (row.right - 6, row.y + 1), "small", C.DIM, "right")
            self.text(sp.describe(), (row.x + 18, row.y + 19), "small", C.DIM, max_width=half - 24)

    def draw_body_step(self, x: int, y: int, width: int) -> int:
        """The next step of blood or body, once its level is near. Returns where the rest may begin."""
        c = self.game.character
        if not c.body_options or c.level < c.body_level - 1:
            return y
        ready = c.body_obstacle is None
        self.text("Blood and body", (x, y), "bold", C.ACCENT)
        self.text(count(c.body_price, "point") if ready else c.body_obstacle, (x + width, y + (0 if ready else 2)),
                  "body" if ready else "small", C.ACCENT if ready else C.DIM, "right", max_width=width - 110)
        y += 24
        for o in c.body_options:
            lines = self.wrap(o["text"][:1].upper() + o["text"][1:] + ".", width - 16, "small")
            row = pygame.Rect(x, y, width, 22 + 15 * len(lines))
            if ready:
                self.list_row(row, False, lambda _pos, key=o["key"]: self.game.train_body(key))
            self.text(o["name"], (row.x + 8, row.y + 1), "body", C.TEXT if ready else C.DIM, max_width=width - 16)
            for i, line in enumerate(lines):
                self.text(line, (row.x + 8, row.y + 19 + 15 * i), "small", C.TEXT if ready else C.DIM)
            y = row.bottom + 2
        return y + 8

    def battle_key(self, event: pygame.event.Event) -> None:
        g, b = self.game, self.game.battle
        keys = {pygame.K_f: combat.FIGHT, pygame.K_p: combat.PARRY, pygame.K_s: combat.SPELL, pygame.K_u: combat.USE,
                pygame.K_r: combat.RUN, pygame.K_h: combat.HIDE, pygame.K_b: combat.BERSERK, pygame.K_a: combat.BREATHE,
                pygame.K_d: combat.DISPEL, pygame.K_w: combat.SWITCH, pygame.K_t: combat.TAME}
        if event.key == pygame.K_TAB:
            self.tab = (self.tab + (-1 if event.mod & pygame.KMOD_SHIFT else 1)) % len(TABS)
        elif b.state != combat.ONGOING:
            if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                g.end_battle()
        elif event.key == pygame.K_BACKSPACE:
            self.battle_back()
        elif b.pending is not None:
            if pygame.K_1 <= event.key <= pygame.K_9:
                n = event.key - pygame.K_1
                if b.pending.ask == "power":
                    self.battle_do(b.power(n + 1))
                elif b.pending.ask == "ally":
                    self.battle_do(b.ally(n))
                elif n < len(b.groups):
                    self.battle_do(b.target(b.groups[n].index))
        elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            self.battle_do(b.repeat())
        elif event.key == pygame.K_r and event.mod & pygame.KMOD_SHIFT and combat.RUN in b.verbs():
            self.battle_do(b.run_all())
        elif event.key in keys:
            self.battle_order(keys[event.key])

    def run(self) -> None:
        clock = pygame.time.Clock()
        keys = 0
        while self.running:
            events = pygame.event.get()
            for event in events:
                self.handle(event)
            self.first_save()
            self.draw()
            pygame.display.flip()
            pressed = any(e.type == pygame.KEYDOWN for e in events)
            keys = keys + 1 if pressed else 0
            if not pressed or keys % 4 == 0:              # with a key held down only now and then, so walking stays smooth
                self.game.prepare()
            clock.tick(30)
        pygame.quit()

    def screenshot(self, path: str) -> None:
        self.draw()
        pygame.image.save(self.screen, path)
