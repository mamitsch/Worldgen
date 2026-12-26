"""The first-person view of a dungeon: turning, walking, what is in sight, and that it tells no secrets."""
import os

import numpy as np
import pytest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
pygame = pytest.importorskip("pygame")

from worldgen import WorldConfig, generate_world
from worldgen.dungeon import THEMES, generate_dungeon
from worldgen.dungeon.delve import LIGHT, Delve
from gameui import art, save
from gameui.app import App
from gameui.crawl import FACES, LOOKS, fabric, look_of
from gameui.game import Game
from gameui.mapview import draw_stair


@pytest.fixture(scope="module")
def world():
    pygame.init()
    pygame.display.set_mode((64, 64))
    return generate_world(WorldConfig.preset("pocket", seed=7))


@pytest.fixture()
def app(world, tmp_path, monkeypatch):
    monkeypatch.setenv("WORLDGEN_SAVES", str(tmp_path / "saves"))
    app = App(Game(world))
    _enter(app)
    return app


def _enter(app, theme="crypt", seed=7):
    game = app.game
    game.delve = Delve(generate_dungeon(seed, floors=3, theme=theme), game.rpg, seed=1)
    game.delve.here.cleared.update(game.delve.floor.packs)  # nobody at home: these tests are about seeing and walking
    game.delve.rng.random = lambda: 0.99
    return game.delve


def _key(app, key):
    app.handle(pygame.event.Event(pygame.KEYDOWN, key=key, mod=0, unicode=""))


def _pixels(app):
    app.draw()
    return pygame.surfarray.array3d(app.screen.subsurface(app.map_area()))


def _stand(app, x, y, facing):
    d = app.game.delve
    d.pos, d.prev = (x, y), None
    d._look()
    app.crawl._note()
    app.crawl.facing = facing


def _passage(floor):
    """A tile, and a direction in which the next two tiles are free floor without anything on them."""
    things = {*floor.traps, *floor.chests, *floor.fountains, floor.up, floor.down}
    for y in range(floor.size):
        for x in range(floor.size):
            for i, (dx, dy) in enumerate(FACES):
                if all(floor.tile(x + dx * k, y + dy * k) == "." and (x + dx * k, y + dy * k) not in things for k in range(3)):
                    return x, y, i
    raise AssertionError("no passage")


def test_every_theme_has_its_own_walls():
    assert set(LOOKS) == set(THEMES)
    shots = {fabric(*look_of(k)[0]).tobytes() for k in LOOKS}
    assert len(shots) == len(LOOKS)


def test_keys_turn_and_walk(app):
    x, y, i = _passage(app.game.delve.floor)
    _stand(app, x, y, i)
    d, (dx, dy) = app.game.delve, FACES[i]
    first = _pixels(app)
    _key(app, pygame.K_RIGHT)
    assert app.crawl.facing == (i + 1) % 4 and d.pos == (x, y)
    assert np.abs(_pixels(app).astype(int) - first).mean() > 1
    _key(app, pygame.K_LEFT)
    assert np.array_equal(_pixels(app), first)
    _key(app, pygame.K_UP)
    assert d.pos == (x + dx, y + dy) and app.crawl.facing == i
    app.draw()
    _key(app, pygame.K_DOWN)                                # back without turning round
    app.draw()
    assert d.pos == (x, y) and app.crawl.facing == i


def test_f8_shows_the_plan_and_the_choice_is_kept(app, world):
    assert app.crawling
    eyes = _pixels(app)
    _key(app, pygame.K_F8)
    assert not app.crawling and np.abs(_pixels(app).astype(int) - eyes).mean() > 5
    assert save.settings()["first_person"] is False
    _key(app, pygame.K_F8)
    assert app.crawling and np.array_equal(_pixels(app), eyes)
    _key(app, pygame.K_F6)                                 # the plain look has only the plan, and there the keys mean north and south
    assert not app.crawling
    x, y, i = _passage(app.game.delve.floor)
    _stand(app, x, y, 0)
    _key(app, (pygame.K_UP, pygame.K_RIGHT, pygame.K_DOWN, pygame.K_LEFT)[i])
    assert app.game.delve.pos == (x + FACES[i][0], y + FACES[i][1])


def test_n_hides_the_small_plan_and_the_choice_is_kept(app, world):
    with_plan, corner = _pixels(app), app.crawl.plan_rect.copy()
    assert corner.w and corner.w * 4 <= app.map_area().w
    _key(app, pygame.K_n)
    assert np.abs(_pixels(app).astype(int) - with_plan).mean() > 0.5 and not app.crawl.plan_rect.w
    assert save.settings()["small_plan"] is False and not App(Game(world)).crawl.show_plan
    _key(app, pygame.K_n)
    assert np.array_equal(_pixels(app), with_plan)


def _niche(app, kind):
    """A room with a stair in a niche of its north wall, all of it known; returns the tile of the stair."""
    d = app.game.delve
    f, n = d.floor, d.floor.size
    rows = [["#"] * n for _ in range(n)]
    for y in range(6, 13):
        rows[y][5:14] = "." * 9
    rows[5][9] = "."
    f.grid = rows if isinstance(f.grid[0], list) else ["".join(r) for r in rows]
    f.up, f.down = ((9, 5), (1, 1)) if kind == "stair_up" else ((1, 1), (9, 5))
    for what in (f.chests, f.fountains, f.traps):
        what.clear()
    d.here.seen.update((x, y) for x in range(n) for y in range(n))
    return 9, 5


@pytest.mark.parametrize("kind", ["stair_up", "stair_down"])
def test_a_stair_leads_through_the_ceiling_or_the_floor(app, kind):
    x, y = _niche(app, kind)
    d, size = app.game.delve, app.map_area().size
    stair = next(f for f in d.view()["features"] if f["kind"] == kind)
    assert stair["way"] == (0, -1)                         # from the room into the niche
    for back, facing in ((0, 0), (1, 0), (2, 0), (0, 2), (0, 1)):
        _stand(app, x, y + back, facing)
        view = d.view()
        seen = pygame.surfarray.array3d(app.crawl._paint(size, view, "crypt")).astype(int)
        bare = pygame.surfarray.array3d(app.crawl._paint(size, {**view, "features": [f for f in view["features"] if f["kind"] != kind]}, "crypt"))
        rows = np.flatnonzero((np.abs(seen - bare).sum(2) > 24).sum(0) > 20)
        assert len(rows), (back, facing)
        if facing:                                         # turned away the party still sees the edge of the opening
            assert rows[-1] < size[1] * 0.4 if kind == "stair_up" else True
        elif kind == "stair_up":                           # from the floor to above the edge of the ceiling
            assert rows[0] < size[1] * 0.32 and rows[-1] > size[1] * 0.65
        else:                                              # an opening in the floor, and the way on in the wall behind it
            assert rows[-1] > size[1] * 0.65 and (seen[size[0] // 2, size[1] // 2:].sum(1) < 30).sum() > 60 / (1 + back)


def test_a_free_standing_stair_is_solid_from_behind_and_hides_what_is_behind_it(app):
    _niche(app, "stair_up")
    d, size = app.game.delve, app.map_area().size
    d.floor.up = (9, 9)
    view, chest = d.view(), {"kind": "chest", "x": 9, "y": 10, "open": False}
    assert next(f for f in view["features"] if f["kind"] == "stair_up")["way"] == (0, -1)
    _stand(app, 9, 7, 2)                                   # north of it, looking at its back
    view = d.view()
    paint = lambda *more: pygame.surfarray.array3d(app.crawl._paint(size, {**view, "features": [*view["features"], *more]}, "crypt"))
    assert np.array_equal(paint(), paint(chest))
    _stand(app, 9, 12, 0)                                  # in front of it the chest is in sight
    view = d.view()
    assert not np.array_equal(paint(), paint(chest))


def test_a_party_that_arrives_looks_into_the_room(app):
    d = app.game.delve
    d.pos, d.prev = _niche(app, "stair_up"), None
    app.crawl._seen_at = (d.dungeon.name, d.depth + 1, (3, 3))
    app.draw()
    assert app.crawl.facing == 2                           # south, away from the wall of the niche


@pytest.mark.parametrize("painted", (False, True))
def test_the_plan_shows_which_stair_goes_down(painted, monkeypatch):
    monkeypatch.setattr(art, "INK", painted)
    box = pygame.Rect(0, 0, 40, 40)
    first, last = pygame.Rect(4, 33, 32, 3), pygame.Rect(4, 4, 32, 3)       # inside the lowest and the highest step, clear of the outline
    turn = lambda r: pygame.Rect(40 - r.bottom, r.x, r.h, r.w)
    for way, near, far in (((0, -1), first, last), ((1, 0), turn(first), turn(last))):
        for down in (True, False):
            surf = pygame.Surface(box.size)
            draw_stair(surf, box, down, way)
            assert (sum(pygame.transform.average_color(surf, near)[:3]) > sum(pygame.transform.average_color(surf, far)[:3])) == down


def test_clicks_turn_walk_and_use_the_plan(app):
    d = app.game.delve
    x, y, i = _passage(d.floor)
    _stand(app, x, y, i)
    app.draw()
    area, (dx, dy) = app.map_area(), FACES[i]
    app.click((area.x + 5, area.centery))
    assert app.crawl.facing == (i - 1) % 4
    app.draw()
    app.click((area.right - 5, area.bottom - 60))
    assert app.crawl.facing == i
    app.draw()
    app.click((area.centerx, area.centery + 40))
    assert d.pos == (x + dx, y + dy)
    app.draw()
    plan, t = app.crawl.plan, app.crawl.plan._tile
    app.click((plan._origin[0] + x * t + t // 2, plan._origin[1] + y * t + t // 2))
    app.draw()
    assert d.pos == (x, y) and FACES[app.crawl.facing] == (-dx, -dy)      # it looks where it walked


def test_the_light_reaches_down_a_passage_but_not_through_doors(app):
    d = app.game.delve
    f = d.floor
    for y in range(f.size):
        for x in range(f.size):
            if f.tile(x, y) != ".":
                continue
            d.here.seen.clear()
            d.pos = (x, y)
            d._look()
            room = f.room_of(x, y)
            for tx, ty in d.here.seen:
                assert room or max(abs(tx - x), abs(ty - y)) <= LIGHT
            for dx, dy in FACES:
                blocked = False
                for k in range(1, LIGHT + 1):
                    p = (x + dx * k, y + dy * k)
                    assert blocked or p in d.here.seen
                    blocked = blocked or f.tile(*p) != "."


def test_an_unfound_secret_door_looks_like_the_wall(app):
    for seed in range(1, 40):
        d = _enter(app, seed=seed)
        f = d.floor
        spots = [(x, y, i) for y in range(f.size) for x in range(f.size) if f.tile(x, y) == "S"
                 for i, (dx, dy) in enumerate(FACES) if f.tile(x - dx, y - dy) == "."]
        if spots:
            break
    x, y, i = spots[0]
    _stand(app, x - FACES[i][0], y - FACES[i][1], i)
    hidden = _pixels(app)
    view = d.view()
    assert view["map"][y][x] == "#"
    d.here.secrets.add((x, y))
    assert np.abs(_pixels(app).astype(int) - hidden).mean() > 1


def test_things_stand_in_the_view_and_every_place_can_be_drawn(app):
    for n, theme in enumerate(LOOKS):
        d = _enter(app, theme, seed=n + 1)
        f = d.floor
        spots = [*f.chests, *f.fountains, f.up, f.down]
        for x, y in [s for s in spots if s][:4]:
            for i, (dx, dy) in enumerate(FACES):
                at = (x - dx, y - dy)
                if f.tile(*at) != ".":
                    continue
                _stand(app, *at, i)
                full = d.view()
                size = app.map_area().size
                bare = pygame.surfarray.array3d(app.crawl._paint(size, {**full, "features": []}, theme)).astype(int)
                seen = pygame.surfarray.array3d(app.crawl._paint(size, full, theme)).astype(int)
                assert (np.abs(seen - bare).sum(2) > 24).sum() > 1500, (theme, x, y)
                break
            _stand(app, x, y, 0)
            app.draw()
    node = {**d.view(), "features": [{"kind": "node", "what": w, "x": d.pos[0], "y": d.pos[1]} for w in ("ore", "fungus", "crystal", "unheard of")]}
    app.crawl._paint((300, 300), node, "crypt")
