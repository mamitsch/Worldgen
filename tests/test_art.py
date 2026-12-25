"""The retro look: every creature, item and figure has a picture, and the plain look stays one key away."""
import os
import re

import numpy as np
import pytest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
pygame = pytest.importorskip("pygame")

from worldgen import WorldConfig, generate_world, rpg
from worldgen.data import fauna, flora, materials
from worldgen.model import Creature, Plant
from worldgen.rpg import items
from gameui import art, save
from gameui.app import App
from gameui.game import Game


@pytest.fixture(scope="module", autouse=True)
def window():
    pygame.init()
    pygame.display.set_mode((64, 64))


@pytest.fixture(scope="module")
def world():
    return generate_world(WorldConfig.preset("pocket", seed=7))


@pytest.fixture()
def app(world, tmp_path, monkeypatch):
    monkeypatch.setenv("WORLDGEN_SAVES", str(tmp_path / "saves"))
    return App(Game(world))


def _picture(app, area=None):
    app.draw()
    return pygame.surfarray.array3d(app.screen.subsurface(area or app.map_area()))


def _seen(image) -> bool:
    return image is not None and pygame.mask.from_surface(image).count() > 20


def test_every_creature_has_a_picture_of_its_own():
    assert not [c.key for c in fauna.FAUNA if not _seen(art.creature(c.key))]
    shots = {pygame.image.tobytes(art.creature(c.key), "RGBA") for c in fauna.FAUNA}
    assert len(shots) > 0.97 * len(fauna.FAUNA)


def test_every_item_has_a_picture_and_unknown_ones_fall_back():
    for it in items.ITEMS:
        assert _seen(art.item(it.key, it.kind, it.name)), it.key
    own = [it for it in items.ITEMS if not art.item_name(it.key, it.kind, it.name).startswith("item/kind_")]
    assert len(own) > 0.9 * len(items.ITEMS)          # a new one may start with the picture of its kind
    assert art.item_name("long_sword~m3~q2~e4", "weapon") == art.item_name("long_sword_plus2", "weapon") == "item/long_sword"
    assert _seen(art.item("never_heard_of_it", "weapon")) and _seen(art.item("", "no such kind"))
    assert art.creature("never_heard_of_it") is None


def test_every_race_and_profession_has_a_figure():
    for race in rpg.PLAYABLE:
        for sex in ("female", "male"):
            for cls in rpg.CLASSES:
                assert _seen(art.figure((race, sex, cls.key))), (race, sex, cls.key)
    assert art.figure(("nobody", "male", "mage")) is None


def test_every_plant_and_material_can_be_drawn():
    for p in flora.FLORA:
        assert _seen(art.plant(Plant(p.key, p.kind, 3, 4, 100))), p.key
    block = art.textures([m.id for m in materials.MATERIALS if m.id])
    for m in materials.MATERIALS:
        if m.id:
            assert block[m.id].max() > 20, m.key


def test_the_sources_of_the_pictures_are_named():
    text = (art.FOLDER / "CREDITS.md").read_text(encoding="utf-8")
    assert "CC0" in text and re.search(r"commit [0-9a-f]{40}", text)


def test_f6_switches_the_look_and_the_choice_is_kept(app, world):
    key = lambda k: app.handle(pygame.event.Event(pygame.KEYDOWN, key=k, mod=0, unicode=""))
    assert app.retro
    painted = _picture(app)
    key(pygame.K_F6)
    assert not app.retro and np.abs(_picture(app).astype(int) - painted).mean() > 3
    assert save.settings() == {"retro": False} and not App(Game(world)).retro
    assert save.files() == []                             # the setting is not taken for a saved game
    key(pygame.K_F6)
    assert np.array_equal(_picture(app), painted)


def test_all_zooms_and_both_maps_draw(app):
    for zoom in (4, 8, 16, 32):
        app.local.zoom = zoom
        assert _picture(app).std() > 5
        x, y = app.map_area().center
        assert app.local.voxel_at((x, y)) == (app.game.x, app.game.y)
    app.game.toggle_map()
    zones = _picture(app)
    app.toggle_zones()
    assert not np.array_equal(_picture(app), zones)


def test_a_fight_shows_the_monsters_and_they_can_be_clicked(app):
    foes = [Creature(k, fauna.BY_KEY[k].kind, fauna.BY_KEY[k].level, 10 + n, 20, 170, 0, k)
            for k, count in (("goblin", 9), ("dragon", 1), ("giant_bat", 4)) for n in range(count)]
    app.game.fight(foes)
    app.draw()
    area = app.map_area()
    assert len(app.battleview.group_rects) == 3
    assert all(area.contains(box.clip(area)) and box.w > 30 and area.left <= box.left and box.right <= area.right
               for box, _i in app.battleview.group_rects)
    app.game.battle.indoors = True
    app.draw()


def test_a_broken_settings_file_does_no_harm(app):
    save.folder().mkdir(parents=True, exist_ok=True)
    (save.folder() / "window.json").write_text("{ nonsense")
    assert save.settings() == {}
