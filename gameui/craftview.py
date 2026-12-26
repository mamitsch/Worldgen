"""The picture of the crafting screen: the crafts, what they make, and what the picked thing takes."""
from __future__ import annotations

import pygame

from worldgen import rpg

from . import art
from .party import describe_item
from .workshop import GRADES, SALVAGE, TABS

TEXT, DIM, ACCENT, BAD, GOOD = (222, 212, 192), (150, 140, 122), (224, 178, 92), (196, 92, 76), (136, 190, 112)


def _hours(minutes: int) -> str:
    h, m = divmod(minutes, 60)
    return " ".join(t for t in (f"{h} h" if h else "", f"{m} min" if m or not h else "") if t)


def draw(app, rect: pygame.Rect, area: pygame.Rect) -> None:
    g, shop = app.game, app.game.workshop
    clock_w = app.text(g.clock_label(), (rect.right - 10, rect.y + 6), "body", DIM, "right")
    app.text("Crafting" + (f" in {g.town_here().name}" if shop.tier else " in the open"), (rect.x + 10, rect.y + 5), "bold", ACCENT,
             max_width=rect.w - clock_w - 40)
    x, y, w = area.x + 10, area.y + 8, area.w - 20
    bw = (w - 4 * (len(TABS) - 1)) // len(TABS)
    for i, (key, name) in enumerate(TABS):
        app.button(pygame.Rect(x + i * (bw + 4), y, bw, 28), name.replace("Blacksmithing", "Smithing").replace("Leatherworking", "Leather"), lambda _pos, key=key: shop.open(key), active=key == shop.craft)
    y += 34
    if shop.graded:
        bw = (w - 4 * (len(GRADES) - 1)) // len(GRADES)
        for i, (grade, name) in enumerate(GRADES):
            app.button(pygame.Rect(x + i * (bw + 4), y, bw, 24), name, lambda _pos, k=grade: shop.show(k), active=grade == shop.grade)
        y += 30
    left = pygame.Rect(x, y, int(w * 0.46), area.bottom - 8 - y)
    right = pygame.Rect(left.right + 14, y, x + w - left.right - 14, left.h)
    _list(app, shop, left)
    _detail(app, shop, right)


def _list(app, shop, r: pygame.Rect) -> None:
    rows = shop.rows()
    y = r.y
    pieces = shop.craft in ("enchanting", SALVAGE)
    if not pieces:
        app.button(pygame.Rect(r.x, y, r.w, 22), "Showing: what can be made now" if shop.ready_only else "Showing: everything",
                   lambda _pos: setattr(shop, "ready_only", not shop.ready_only))
        y += 27
    if not rows:
        app.paragraph("Nothing in the packs can be taken apart. Worn things have to be taken off first." if shop.craft == SALVAGE else
                      "The party has nothing that takes an enchantment." if pieces else
                      "Nothing of this can be made now. Click above to see everything and what it takes.", r.x, y + 4, r.w, "body", DIM)
        return
    fit = max(1, (r.bottom - y) // 24)
    shop.scroll = max(0, min(shop.scroll, len(rows) - fit))
    for i, row in enumerate(rows[shop.scroll:shop.scroll + fit], shop.scroll):
        line = pygame.Rect(r.x, y, r.w, 23)
        app.list_row(line, i == shop.picked, lambda _pos, i=i: shop.pick(i))
        item = row.item
        if item is not None and app.retro:
            app.icon(art.item(item.key, item.kind, item.name, 22), line.x + 2, y)
        if pieces:
            note, colour, ok = row.owner.name + (", worn" if row.slot else ""), DIM, True
        else:
            look = shop.look(row)
            ok = look["obstacle"] is None
            note, colour = (f"{look['chance']} %", GOOD) if ok else (f"level {row.level}", DIM)
        app.text(row.item.name if pieces else rpg.ITEM_BY_KEY[item.base].name if row.gear and item.base else row.name, (line.x + 28, y + 2), "body", TEXT if ok else DIM, max_width=r.w - 28 - (112 if pieces else 62))
        app.text(note, (line.right - 5, y + 3), "small", colour, "right", max_width=108)
        y += 24


def _detail(app, shop, r: pygame.Rect) -> None:
    recipe, target = shop.current()
    who = shop.crafter
    y = r.y
    if recipe is None and target is None:
        app.paragraph("Ore comes from digging (B) and from veins in dungeons, herbs from gathering (G), hides from beasts, essences from "
                      "creatures of magic and from magic things taken apart.", r.x, y, r.w, "small", DIM)
        return
    if recipe is None:
        skill, key, n = rpg.salvage_of(target.item)
        app.text(target.item.name, (r.x, y), "bold", ACCENT, max_width=r.w)
        y = app.paragraph(describe_item(target.item), r.x, y + 22, r.w, "small", DIM) + 8
        y = app.paragraph(f"{who.name} gets about {n} {rpg.ITEM_BY_KEY[key].name} out of it. The piece is destroyed.", r.x, y, r.w, "body", TEXT)
        app.paragraph(f"{rpg.SKILL_BY_KEY[skill].name} {who.skill(skill)} helps to save more.", r.x, y + 4, r.w, "small", DIM)
        return
    if target is not None:                                  # the enchantments this piece takes
        app.text(f"{target.item.name}, {target.owner.name}", (r.x, y), "bold", ACCENT, max_width=r.w)
        y += 22
        changes = shop.changes(target)
        step = pygame.Rect(r.x, y, r.w, 19)
        for i, c in enumerate(changes):
            row = pygame.Rect(r.x + (i % 2) * (r.w // 2), y + (i // 2) * 21, r.w // 2 - 4, step.h + 1)
            app.list_row(row, i == shop.change, lambda _pos, i=i: setattr(shop, "change", i))
            app.text(c.name.replace("Enchant to ", "Enchant "), (row.x + 4, row.y + 2), "small",
                     TEXT if shop.look(c)["obstacle"] is None else DIM, max_width=row.w - 6)
        y += (len(changes) + 1) // 2 * 21 + 8
        result = rpg.changed(recipe, target.item)
    else:
        result = recipe.item
    app.text(result.name + (f" x{recipe.count}" if recipe.count > 1 else ""), (r.x, y), "bold", ACCENT, max_width=r.w)
    y = app.paragraph(describe_item(result), r.x, y + 21, r.w, "small", DIM) + 6
    look = shop.look(recipe)
    for n in look["needs"]:
        app.text(n["name"], (r.x, y), "body", TEXT, max_width=r.w - 100)
        app.text(f"{n['need']}, have {n['have']}", (r.right, y), "body", GOOD if n["have"] >= n["need"] else BAD, "right")
        y += 20
    y += 6
    app.text(f"{who.name}: {rpg.SKILL_BY_KEY[recipe.craft].name} {look['skill']}, needs about {look['difficulty']}", (r.x, y), "small", DIM, max_width=r.w)
    y += 18
    if look["obstacle"] is None:
        app.text(f"{look['chance']} % to succeed, {_hours(recipe.minutes)}", (r.x, y), "body", GOOD, max_width=r.w)
        y += 20
        y = app.paragraph("Failure costs half the materials" + (", never the piece. Of the same rune only the strongest piece worn counts." if target else ". Great skill makes better pieces." if recipe.gear else "."),
                          r.x, y, r.w, "small", DIM)
    else:
        text = look["obstacle"]
        y = app.paragraph(text[:1].upper() + text[1:] + ".", r.x, y, r.w, "body", BAD)
    if target is None and result.kind != "material":
        y = app.paragraph("A shop pays for self-made goods only what the materials are worth.", r.x, y + 6, r.w, "small", DIM)
    hire = shop.hire(recipe)
    if shop.tier:
        text = hire["obstacle"]
        app.paragraph(f"A craftsman here does it for {hire['price']} gold, with your materials." if text is None else
                      f"Craftsman for hire: {text}.", r.x, y + 6, r.w, "small", DIM)


def draw_actions(app, rect: pygame.Rect) -> None:
    g, shop = app.game, app.game.workshop
    app.panel(rect)
    inner = rect.inflate(-20, -20)
    recipe, target = shop.current()
    app.text(f"{g.character.name} at work", (inner.x, inner.y), "title", ACCENT, max_width=inner.w)
    ready = (recipe is None and target is not None) or (recipe is not None and shop.look(recipe)["obstacle"] is None)
    label = "Take apart" if shop.craft == SALVAGE else "Enchant" if shop.craft == "enchanting" else "Make it"
    app.button(pygame.Rect(inner.x, inner.y + 36, 150, 48), label, lambda _pos: app.ask_make(), hint="ENTER", dim=not ready)
    hire = shop.hire(recipe) if recipe is not None else {"obstacle": "no recipe", "price": 0}
    app.button(pygame.Rect(inner.x + 158, inner.y + 36, 150, 48), "Hire", lambda _pos: app.ask_make(hired=True),
               hint=f"P, {hire['price']} gold" if hire["price"] else "P, in town", dim=hire["obstacle"] is not None)
    app.button(pygame.Rect(inner.x + 316, inner.y + 36, 150, 48), "Close", lambda _pos: g.close_workshop(), hint="ESC")
    app.text("1 to 6 picks who works. The whole party's materials are used.",
             (inner.x, inner.y + 96), "small", DIM, max_width=inner.w)


def key(app, event) -> None:
    """The keys of the screen; Escape is with the others in ``App.handle``."""
    shop = app.game.workshop
    if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
        app.ask_make()
    elif event.key == pygame.K_p:
        app.ask_make(hired=True)
    elif event.key in (pygame.K_UP, pygame.K_DOWN):
        shop.pick(max(0, min(len(shop.rows()) - 1, shop.picked + (1 if event.key == pygame.K_DOWN else -1))))
        shop.scroll = max(min(shop.scroll, shop.picked), shop.picked - 12)
    elif event.key in (pygame.K_LEFT, pygame.K_RIGHT):
        names = [k for k, _ in TABS]
        shop.open(names[(names.index(shop.craft) + (1 if event.key == pygame.K_RIGHT else -1)) % len(names)])
    elif pygame.K_1 <= event.key <= pygame.K_9:
        app.select_character(event.key - pygame.K_1)
    elif event.key == pygame.K_TAB:
        app.cycle_tab()
