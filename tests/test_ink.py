"""The ink look: F10 switches it on and off, it leaves the other looks alone, and every map view can be painted."""
import os

import numpy as np
import pytest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
pygame = pytest.importorskip("pygame")

from worldgen import WorldConfig, generate_world
from worldgen.dungeon import generate_dungeon
from worldgen.dungeon.delve import Delve
from gameui import art, ink, save
from gameui.app import App
from gameui.game import Game


@pytest.fixture(scope="module")
def world():
    pygame.init()
    pygame.display.set_mode((64, 64))
    return generate_world(WorldConfig.preset("pocket", seed=7))


@pytest.fixture()
def app(world, tmp_path, monkeypatch):
    monkeypatch.setenv("WORLDGEN_SAVES", str(tmp_path / "saves"))
    app = App(Game(world))
    yield app
    art.set_plain(False)


def _key(app, key):
    app.handle(pygame.event.Event(pygame.KEYDOWN, key=key, mod=0, unicode=""))


def _pixels(app):
    app.draw()
    return pygame.surfarray.array3d(app.screen.subsurface(app.map_area()))


def _is_paper(pixels):
    """Most of the sheet is bare, warm paper."""
    light = (pixels.astype(int).sum(axis=2) > 540) & (pixels[..., 0] >= pixels[..., 2])
    return light.mean() > 0.35


def test_f10_switches_the_ink_and_the_choice_is_kept(app):
    before = _pixels(app)
    assert not app.ink and not _is_paper(before)
    _key(app, pygame.K_F10)
    assert app.ink and save.settings()["ink"] and _is_paper(_pixels(app))
    _key(app, pygame.K_F10)
    assert not app.ink and not save.settings()["ink"]
    assert np.array_equal(_pixels(app), before)           # the pixel art comes back as it was


def test_the_ink_needs_the_pictures(app):
    _key(app, pygame.K_F6)
    assert not app.retro
    _key(app, pygame.K_F10)
    assert app.ink and app.retro and art.PLAIN
    _key(app, pygame.K_F6)                                # the plain shapes are never washed
    assert not art.PLAIN and not _is_paper(_pixels(app))


@pytest.mark.parametrize("angled", (False, True))
def test_the_land_is_painted_from_above_and_at_an_angle(app, angled):
    if angled:
        _key(app, pygame.K_F7)
    _key(app, pygame.K_F10)
    assert _is_paper(_pixels(app))


def test_the_world_map_is_a_scroll_with_and_without_the_danger_zones(app, world):
    _key(app, pygame.K_F10)
    app.game.mode = "world"
    for danger in (True, False):
        app.worldmap.danger = danger
        app.draw()
        assert app.worldmap._painted().get_size() == (world.shape[1] * 16, world.shape[0] * 16)
    sea = pygame.surfarray.array3d(app.worldmap._painted())[np.repeat(np.repeat(world.fields["ocean"].T, 16, 0), 16, 1)]
    assert sea.mean() > 190                               # the sea is left as paper


def test_the_dungeon_is_painted_and_keeps_the_way_the_party_faces(app):
    game = app.game
    game.delve = Delve(generate_dungeon(7, floors=3, theme="crypt"), game.rpg, seed=1)
    game.delve.here.cleared.update(game.delve.floor.packs)
    app.draw()
    _key(app, pygame.K_RIGHT)
    facing = app.crawl.facing
    _key(app, pygame.K_F10)
    assert app.crawl.facing == facing
    app.crawl.show_plan = False
    pixels = _pixels(app)
    assert (pixels[..., 0].astype(int) >= pixels[..., 2]).mean() > 0.9 and pixels.std() > 8      # ink on warm paper, not an empty sheet


def test_the_same_picture_is_washed_once(app, monkeypatch):
    _key(app, pygame.K_F10)
    app.draw()
    calls = []
    monkeypatch.setattr(ink, "painted", lambda *a, **k: calls.append(1))
    app.draw()
    assert not calls
