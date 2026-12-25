"""The angled view of the land: directions, clicks, turning, and houses that open."""
import os

import numpy as np
import pytest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
pygame = pytest.importorskip("pygame")

from worldgen import WorldConfig, generate_world
from gameui import save
from gameui.app import App
from gameui.game import Game
from gameui.iso import WIDTHS, IsoMap


@pytest.fixture(scope="module")
def world():
    pygame.init()
    pygame.display.set_mode((64, 64))
    return generate_world(WorldConfig.preset("pocket", seed=7))


@pytest.fixture()
def app(world, tmp_path, monkeypatch):
    monkeypatch.setenv("WORLDGEN_SAVES", str(tmp_path / "saves"))
    return App(Game(world))


def _key(app, key):
    app.handle(pygame.event.Event(pygame.KEYDOWN, key=key, mod=0, unicode=""))


def _pixels(app):
    app.draw()
    return pygame.surfarray.array3d(app.screen.subsurface(app.map_area()))


def test_f7_switches_the_angle_and_the_choice_is_kept(app, world):
    assert app.local is app.flat
    above = _pixels(app)
    _key(app, pygame.K_F7)
    assert app.local is app.iso and np.abs(_pixels(app).astype(int) - above).mean() > 5
    again = App(Game(world))
    assert again.local is again.iso
    _key(app, pygame.K_F6)                                 # the plain look knows only the view from above
    assert app.local is app.flat
    _key(app, pygame.K_F7)                                 # asking for the angle brings the pictures back
    assert app.retro and app.local is app.iso
    _key(app, pygame.K_F7)
    assert app.local is app.flat and save.settings() == {"angled": False, "retro": True}


def test_a_step_goes_where_the_screen_says(app):
    """Whatever the turn: the column the party walks to lies in the direction of the key."""
    iso, rect = IsoMap(app.game), pygame.Rect(0, 0, 640, 560)
    for turn in range(4):
        iso.turn = turn
        reached = set()
        for right, down in ((0, -1), (1, 0), (0, 1), (-1, 0), (1, 1), (-1, 1), (1, -1), (-1, -1)):
            dx, dy = iso.steer(right, down)
            a, b = iso._to_view(dx, dy)
            across, along = a - b, a + b
            assert np.sign(across) == right and np.sign(along) == down
            reached.add((dx, dy))
        assert len(reached) == 8


def test_clicks_find_the_column_that_is_seen(app):
    game, iso = app.game, app.iso
    app.toggle_angle()
    checked = 0
    for turn in range(4):
        for width in WIDTHS:
            iso.turn, iso.width = turn, width
            app.draw()
            scene, rect = iso._scene[1], app.map_area()
            r = scene["r"]
            foot = rect.x + int(scene["sx"][r, r]) + width // 2, rect.y + int(scene["sy"][r, r]) + width // 4
            assert iso.voxel_at(foot) == (game.x, game.y)
            for da, db in ((3, -2), (-4, 1), (0, -3), (2, 5)):
                a, b = r + da, r + db
                pos = rect.x + int(scene["sx"][a, b]) + width // 2, rect.y + int(scene["sy"][a, b]) + width // 4
                in_front = [(a + i, b + j) for i in range(9) for j in range(9) if i + j and abs(i - j) <= 1]
                if any(scene["high"][q] + scene["lift"][q] - scene["high"][a, b] > (q[0] + q[1] - a - b - 1) * width / 4 for q in in_front):
                    continue                               # something may stand before it
                dx, dy = iso._to_map(da, db)
                assert iso.voxel_at(pos) == (game.x + dx, game.y + dy)
                checked += 1
    assert checked >= 5


def test_moving_with_the_keys_and_the_pad(app):
    game = app.game
    app.toggle_angle()
    for turn in range(4):
        app.iso.turn = turn
        for key, screen in ((pygame.K_UP, (0, -1)), (pygame.K_RIGHT, (1, 0))):
            game.grace, before = 99, (game.x, game.y)
            step = app.iso.steer(*screen)
            col = game.column(game.x + step[0], game.y + step[1])
            _key(app, key)
            if (game.x, game.y) != before:
                assert (game.x - before[0], game.y - before[1]) == step and not col[0].water[col[1], col[2]]
            if game.busy:
                return


def test_houses_open_when_the_party_is_inside_or_hidden_behind(world):
    game = Game(world)
    size = game.cfg.chunk_size
    house = next(st for i in (-1, 0, 1) for j in (-1, 0, 1) for st in game.structures(game.x // size + i, game.y // size + j)
                 if st.kind == "building" and not st.ruined)
    iso, screen = IsoMap(game), pygame.Surface((640, 560))

    def is_open():
        iso.draw(screen, screen.get_rect())
        return next(q[3] for q in iso._scene[1]["houses"] if q[2] is house or (q[2].x, q[2].y) == (house.x, house.y))
    game.x, game.y = house.x + house.w // 2, house.y + house.h // 2
    assert is_open()
    game.x, game.y = house.x - 1, house.y - 1               # behind its far corner
    assert is_open()
    iso.turn = 2                                           # seen from the other side the party stands in front of it
    assert not is_open()
    iso.turn = 0
    game.x, game.y = house.x + house.w + 1, house.y + house.h + 1
    assert not is_open()


def test_water_is_level_and_the_whole_world_can_be_drawn(world):
    f, screen = world.fields, pygame.Surface((320, 280))
    rng = np.random.default_rng(3)
    for _ in range(12):
        x, y = int(rng.integers(world.config.width)), int(rng.integers(world.config.height))
        game = Game(world, start_tile=(x, y))
        ground = game.ground(game.x // game.cfg.chunk_size, game.y // game.cfg.chunk_size)
        assert (ground.level >= ground.surface).all() and (ground.level == ground.surface)[~ground.water & ~ground.ice].all()
        if f["ocean"][y, x] and ground.water.all():
            assert np.ptp(ground.level) == 0
        IsoMap(game, 32, int(rng.integers(4))).draw(screen, screen.get_rect())
        assert pygame.surfarray.array3d(screen).std() > 5


def test_the_goal_of_a_quest_is_marked(world, monkeypatch):
    from types import SimpleNamespace
    game, screen = Game(world), pygame.Surface((640, 560))
    iso = IsoMap(game)
    iso.draw(screen, screen.get_rect())
    plain = pygame.surfarray.array3d(screen)
    for look in ("", "wolf"):
        quest = SimpleNamespace(look=look)
        monkeypatch.setattr(game.quests, "dens", lambda tile, q=quest: [q])
        monkeypatch.setattr(game.quests, "den_of", lambda q: (game.x - 3, game.y + 4))
        iso.draw(screen, screen.get_rect())
        changed = np.argwhere(np.abs(pygame.surfarray.array3d(screen).astype(int) - plain).sum(2) > 30)
        assert len(changed) > 60 and abs(changed.mean(0) - (320 - 7 * 16, 280 + 8 - 30)).max() < 40


def test_roofs_rise_to_one_ridge(world):
    iso = IsoMap(Game(world))
    gable, hip = (0, 0, 8, 5, "along x", 10), (0, 0, 6, 6, "hip", 10)
    assert [iso._rise(gable, 3, j) for j in range(6)] == [0, 10, 20, 20, 10, 0]
    assert iso._rise(gable, 0, 2) == iso._rise(gable, 8, 2) == 20      # the ridge runs from end to end
    assert iso._rise(hip, 0, 3) == 0 and iso._rise(hip, 3, 3) == 30


def test_stones_of_a_mountain_differ():
    from gameui import art
    from worldgen.data import materials as M
    tones = {art._STONE[m.key] for m in M.MATERIALS if m.key in art._STONE}
    assert len(tones) == len(art._STONE)
