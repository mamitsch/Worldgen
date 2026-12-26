"""The ink look: the game starts in it, F10 goes to the pixel art and back, every view is painted, and red is for fights."""
import os

import numpy as np
import pytest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
pygame = pytest.importorskip("pygame")

from worldgen import WorldConfig, generate_world
from worldgen.data import fauna
from worldgen.dungeon import generate_dungeon
from worldgen.dungeon.delve import Delve
from gameui import art, beasts, folk, ink, save, yaoguai
from gameui.app import App
from gameui.game import Game
from gameui.look import C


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
    art.set_ink(False)
    C.fight(False)
    C.use(False)


def _key(app, key):
    app.handle(pygame.event.Event(pygame.KEYDOWN, key=key, mod=0, unicode=""))


def _pixels(app):
    app.draw()
    return pygame.surfarray.array3d(app.screen.subsurface(app.map_area()))


def _is_paper(pixels):
    """Most of the sheet is bare, warm paper."""
    light = (pixels.astype(int).sum(axis=2) > 540) & (pixels[..., 0] >= pixels[..., 2])
    return light.mean() > 0.35


def _red(pixels):
    """How many pixels are blood red."""
    r, g, b = (pixels[..., i].astype(int) for i in range(3))
    return int(((r > 110) & (g < 45) & (b < 50)).sum())


def test_f10_goes_to_the_pixels_and_back_and_the_choice_is_kept(app, world):
    painted = _pixels(app)
    assert app.ink and _is_paper(painted)
    _key(app, pygame.K_F10)
    assert not app.ink and save.settings()["look"] == "pixels" and not _is_paper(_pixels(app))
    assert not App(Game(world)).ink
    _key(app, pygame.K_F10)
    assert app.ink and save.settings()["look"] == "ink"
    assert np.array_equal(_pixels(app), painted)          # the same strokes again


def test_the_ink_needs_the_pictures(app):
    _key(app, pygame.K_F6)                                # the plain shapes are never painted
    assert not app.retro and not art.INK and not _is_paper(_pixels(app))
    _key(app, pygame.K_F10)
    assert app.ink and app.retro and art.INK and _is_paper(_pixels(app))


def test_the_whole_window_is_one_sheet(app):
    app.draw()
    whole = pygame.surfarray.array3d(app.screen)
    w, h = app.screen.get_size()
    for part in (whole[:w // 2, :h // 2], whole[w // 2:, :h // 2], whole[:w // 2, h // 2:], whole[w // 2:, h // 2:]):
        assert _is_paper(part)


@pytest.mark.parametrize("angled", (False, True))
def test_the_land_is_painted_from_above_and_at_an_angle(app, angled):
    if angled:
        _key(app, pygame.K_F7)
    assert _is_paper(_pixels(app))


def test_the_world_map_is_a_scroll_with_and_without_the_danger_zones(app, world):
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
    for _ in range(2):
        _key(app, pygame.K_F10)
        assert app.crawl.facing == facing
    pixels = _pixels(app)
    assert (pixels[..., 0].astype(int) >= pixels[..., 2]).mean() > 0.8 and pixels.std() > 8      # ink on warm paper, not an empty sheet


def test_blood_red_is_kept_for_fights(app):
    game = app.game
    app.draw()
    assert _red(pygame.surfarray.array3d(app.screen)) == 0
    game.mode = "world"
    app.draw()
    assert _red(pygame.surfarray.array3d(app.screen)) == 0
    game.mode = "local"
    game.fight([game.creatures_near(200)[0][3]])
    assert game.battle
    app.draw()
    assert _red(pygame.surfarray.array3d(app.screen)) > 500
    game.battle = None
    app.draw()
    assert _red(pygame.surfarray.array3d(app.screen)) == 0


def test_the_sheet_and_the_strokes_are_made_once(app, monkeypatch):
    app.draw()
    calls = []
    for name in ("ground", "house", "paper"):
        real = getattr(ink, name)
        if not hasattr(real, "cache_info"):
            monkeypatch.setattr(ink, name, lambda *a, _real=real, _name=name, **k: calls.append(_name) or _real(*a, **k))
    app.draw()
    assert "ground" not in calls and "house" not in calls


@pytest.mark.parametrize("look", ("pixels", "plain"))
def test_the_other_looks_still_draw_every_view(app, look):
    _key(app, pygame.K_F10 if look == "pixels" else pygame.K_F6)
    game, seen = app.game, []
    for prepare in (lambda: None, lambda: _key(app, pygame.K_F7) if look == "pixels" else app.local.change_zoom(-1), lambda: setattr(game, "mode", "world"),
                    lambda: (setattr(game, "mode", "local"), game.fight([game.creatures_near(200)[0][3]]))):
        prepare()
        seen.append(_pixels(app))
        assert not _is_paper(seen[-1]) and seen[-1].std() > 5
    assert all(not np.array_equal(a, b) for a, b in zip(seen, seen[1:]))


def test_every_creature_has_a_painting_of_its_own(app):
    kinds = {}
    for key in fauna.BY_KEY:
        assert beasts.painted(key), key
    for key in beasts.KINDS:
        assert key in fauna.BY_KEY
        image = art.creature(key, 24)
        cover = pygame.surfarray.array_alpha(image)
        assert image.get_size() == (24, 24) and 0.06 < (cover > 128).mean() < 0.85, key
        assert cover[:, 14:].max() > 200, key                       # it stands on the ground
        kinds[key] = pygame.image.tobytes(image, "RGBA")
    assert len(set(kinds.values())) == len(kinds)
    left, right = art.creature("wolf", 32), art.creature("wolf", 32, True)
    assert pygame.image.tobytes(pygame.transform.flip(left, True, False), "RGBA") == pygame.image.tobytes(right, "RGBA")


def test_every_people_has_a_figure_in_every_profession(app):
    from worldgen.rpg.classes import CLASS_BY_KEY
    from worldgen.rpg.races import PLAYABLE
    seen = {}
    for race in PLAYABLE:
        for k, trade in enumerate(CLASS_BY_KEY):
            image = folk.figure(race, k % 2 == 0, trade, 24)
            assert image is not None, (race, trade)
            cover = pygame.surfarray.array_alpha(image) > 128
            assert 0.06 < cover.mean() < 0.85 and cover[:, 14:].any(), (race, trade)
            seen[race, trade] = pygame.image.tobytes(image, "RGBA")
    assert len(set(seen.values())) == len(seen)
    look = ("dwarf", "male", "fighter")
    whole, bust = art.figure(look, 32), art.figure(look, 32, bust=True)
    assert whole.get_size() == bust.get_size() == (32, 32)
    assert pygame.image.tobytes(whole, "RGBA") != pygame.image.tobytes(bust, "RGBA")


def test_the_variants_of_a_monster_look_different(app):
    for species in ("dragon", "orc", "wolf", "will_o_wisp", "sea_monster"):
        plain = beasts.beast(species, 48)
        assert pygame.image.tobytes(yaoguai.variant(species, 48), "RGBA") == pygame.image.tobytes(plain, "RGBA")
        seen = {pygame.image.tobytes(yaoguai.variant(species, 48, aspect), "RGBA") for aspect in yaoguai.ASPECTS}
        assert len(seen) == len(yaoguai.ASPECTS) and pygame.image.tobytes(plain, "RGBA") not in seen
    assert yaoguai.variant("nobody", 48, "flame") is None
