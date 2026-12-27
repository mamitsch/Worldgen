"""The picture of the screen on which fate rolls a character, see ``fateroll``."""
from __future__ import annotations

import pygame

from worldgen import rpg
from worldgen.rpg.fate import GIFT_WORDS

from . import art
from .fateroll import KEEP, label, origin
from .look import C
from .party import ATTRIBUTE_NAMES

GIFT_H = 84


def draw(app, area: pygame.Rect, top: int) -> None:
    """Everything below the name: origin and gift on the left, professions in the middle, values on the right."""
    c = app.game.creation
    x, w = area.x + 12, area.w - 24
    left, mid = int(w * 0.40), int(w * 0.25)
    _origin(app, c, pygame.Rect(x, top, left, area.bottom - top - 8))
    _professions(app, c, pygame.Rect(x + left + 12, top, mid, area.bottom - top - 8))
    xa = x + left + mid + 24
    _values(app, c, pygame.Rect(xa, top, x + w - xa, area.bottom - top - 8))


def _origin(app, c, r: pygame.Rect) -> None:
    fate = c.fate.fate
    people = rpg.PEOPLE[fate.people]
    look = fate.people + (f":{fate.blood}" if fate.blood else "")
    figure = art.figure((look, c.sex, c.cls), 96)
    if figure is not None:
        app.screen.blit(figure, (r.x, r.y))
    x, y = r.x + 104, r.y
    app.text(origin(fate), (x, y), "bold", C.ACCENT, max_width=r.right - x)
    y += 22
    lines = []
    if people.blood:
        lines += [("Blood", rpg.BLOOD_BY_KEY[fate.blood or people.blood].name), ("Root", rpg.ELEMENT_BY_KEY[fate.element].name)]
    else:
        lines.append(("Roots", "every Dao open"))
    if fate.technique:
        lines.append(("Training", rpg.TECHNIQUE_BY_KEY[fate.technique].name))
    lines.append(("Karma", str(fate.karma)))
    for name, value in lines:
        app.text(name, (x, y), "small", C.DIM)
        app.text(value, (x + 70, y), "small", C.TEXT, max_width=r.right - x - 70)
        y += 17
    y = _gift(app, fate.gift, pygame.Rect(r.x, max(y, r.y + 98) + 6, r.w, GIFT_H)) + 10
    for name, words in c.explain():
        lines = app.wrap(words, r.w - 66, "small")
        if y + len(lines) * app.fonts["small"].get_linesize() > r.bottom:
            break
        app.text(name, (r.x, y), "small", C.ACCENT, max_width=62)
        y = app.paragraph(words, r.x + 66, y, r.w - 66, "small", C.TEXT) + 2


def _gift(app, gift, r: pygame.Rect) -> int:
    """The gift in a frame of its own: it is what most people roll for. Returns the bottom."""
    wide = r.w - 62
    lines = app.wrap(gift.text[:1].upper() + gift.text[1:] + ".", wide, "small") if gift else []
    r.h = max(48, 44 + len(lines) * app.fonts["small"].get_linesize()) if gift else 34
    pygame.draw.rect(app.screen, C.PANEL_HI if gift else C.PANEL, r, border_radius=4)
    pygame.draw.rect(app.screen, C.ACCENT if gift else C.BORDER, r, 2 if gift else 1, border_radius=4)
    if gift is None:
        app.text("No gift of fate", (r.x + 10, r.y + 8), "body", C.DIM)
        return r.bottom
    image = picture(gift)
    if image is not None:
        app.screen.blit(image, (r.x + 8, r.y + 10))
    app.text(GIFT_WORDS[gift.kind], (r.x + 54, r.y + 5), "small", C.DIM)
    app.text(gift.name, (r.x + 54, r.y + 20), "bold", C.ACCENT, max_width=wide)
    app.paragraph(gift.text[:1].upper() + gift.text[1:] + ".", r.x + 54, r.y + 39, wide, "small", C.TEXT)
    return r.bottom


def picture(gift, size: int = 40) -> "pygame.Surface | None":
    if gift.kind == "beast":
        return art.figure((f"beast:{gift.key}", "female", "young"), size)
    it = rpg.ITEM_BY_KEY[gift.key] if gift.key else rpg.ITEM_BY_KEY["heart_blood_dragon"]
    return art.item(it.key, it.kind, it.name, size)


def _professions(app, c, r: pygame.Rect) -> None:
    app.text("Profession", (r.x, r.y), "bold", C.ACCENT)
    fate, y = c.fate.fate, r.y + 24
    rh = min(24, (r.h - 60) // len(rpg.CLASSES))
    advice = fate.advice()
    for cls in rpg.CLASSES:
        row = pygame.Rect(r.x, y, r.w, rh - 2)
        app.list_row(row, cls.key == c.fate.cls, lambda _pos, key=cls.key: c.set_class(key))
        app.text(cls.name, (row.x + 6, row.y + 2), "body",
                 C.ACCENT if cls.key == advice else C.TEXT if fate.allows(cls.key) else C.FAINT, max_width=row.w - 12)
        y += rh
    cls = rpg.CLASS_BY_KEY[c.fate.cls]
    needs = ", ".join(f"{ATTRIBUTE_NAMES[k]} {v}" for k, v in cls.requirements.items()) or "nothing"
    books = ", ".join(rpg.BOOK_NAMES[b] for b in cls.spellbooks) or "no spells"
    y = app.paragraph(f"{cls.name} needs {needs}. Hit die {cls.hit_die}, {books}.", r.x, y + 6, r.w, "small", C.DIM)
    y = app.paragraph(f"{rpg.CLASS_BY_KEY[advice].name} suits this roll best.", r.x, y + 4, r.w, "small", C.ACCENT)
    if c.fate.wish and c.fate.wish != c.fate.cls:
        app.paragraph(f"You wish for: {rpg.CLASS_BY_KEY[c.fate.wish].name}.", r.x, y + 4, r.w, "small", C.ACCENT)


def _values(app, c, r: pygame.Rect) -> None:
    roll, fate = c.fate, c.fate.fate
    app.text("Attributes", (r.x, r.y), "bold", C.ACCENT)
    app.text("roll", (r.right - 60, r.y + 3), "small", C.DIM, "right")
    app.text("total", (r.right - 4, r.y + 3), "small", C.DIM, "right")
    now, short, y = fate.attributes(roll.order), fate.missing(roll.cls, roll.order), r.y + 24
    needs = rpg.CLASS_BY_KEY[roll.cls].requirements
    for attr, value in roll.order.items():
        row = pygame.Rect(r.x, y, r.w, 25)
        app.list_row(row, attr == roll.picked, lambda _pos, attr=attr: c.swap(attr))
        app.text(ATTRIBUTE_NAMES[attr], (row.x + 6, row.y + 4), "body", C.ACCENT if attr in needs else C.TEXT, max_width=r.w - 88)
        app.text(str(value), (row.right - 60, row.y + 4), "body", C.TEXT, "right")
        change = fate.change(attr)
        if change:
            app.text(f"{change:+d}", (row.right - 32, row.y + 5), "small", C.DIM, "right")
        app.text(str(now[attr]), (row.right - 6, row.y + 4), "bold", C.WARN if attr in short else C.TEXT, "right")
        y += 27
    y = app.paragraph(f"Sum {fate.total}, better than {fate.luck} of 100 rolls.", r.x, y + 4, r.w, "small", C.ACCENT)
    y = app.paragraph("Click two attributes to swap their values.", r.x, y + 2, r.w, "small", C.DIM) + 10
    app.text(f"Kept, {len(roll.kept)} of {KEEP}", (r.x, y), "bold", C.ACCENT)
    y += 22
    if not roll.kept:
        app.paragraph("Keep a good one and roll on.", r.x, y, r.w, "small", C.DIM)
    for i, one in enumerate(roll.kept):
        lines = app.wrap(label(one[0]), r.w - 12, "small")[:2]
        row = pygame.Rect(r.x, y, r.w, 6 + 15 * len(lines))
        app.list_row(row, one is roll.now, lambda _pos, i=i: c.recall(i))
        for k, line in enumerate(lines):
            app.text(line, (row.x + 6, row.y + 2 + 15 * k), "small", C.TEXT, max_width=row.w - 12)
        y = row.bottom + 2


def draw_actions(app, inner: pygame.Rect) -> None:
    g, c = app.game, app.game.creation
    roll = c.fate
    buttons = (("Back", "LEFT", lambda: c.leaf(-1), roll.at == 0), ("Roll", "F2", c.reroll, False),
               ("Let go" if roll.is_kept else "Keep", "UP", c.keep, False), ("Kept", "DOWN", c.recall, not roll.kept),
               ("Create", "ENTER", app.creation_create, c.full or roll.obstacle is not None),
               ("Companions", "F3", c.fill, c.full), ("Dismiss", "F4", app.creation_dismiss, not c.members),
               ("Begin", "F5", g.begin_adventure, not c.members))
    bw = (inner.w - 5 * (len(buttons) - 1)) // len(buttons)
    for k, (name, key, run, dim) in enumerate(buttons):
        app.button(pygame.Rect(inner.x + k * (bw + 5), inner.y + 30, bw, 52), name, lambda _pos, run=run: run(), hint=key, dim=dim)
    app.text(c.advice, (inner.x, inner.y + 92), "small", C.TEXT, max_width=inner.w)
    app.text("Roll as often as you like. LEFT and RIGHT leaf through earlier rolls. Type to change the name.",
             (inner.x, inner.y + 110), "small", C.DIM, max_width=inner.w)


def key(app, event) -> bool:
    """Keys that only this screen has. False: not one of them."""
    c = app.game.creation
    run = {pygame.K_LEFT: lambda: c.leaf(-1), pygame.K_RIGHT: lambda: c.leaf(1), pygame.K_UP: c.keep, pygame.K_DOWN: c.recall}.get(event.key)
    if run is None:
        return False
    run()
    return True
