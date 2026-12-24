"""The UI: game state without pygame, and the window drawn headless."""
import os

import pytest

from worldgen import WorldConfig, generate_world
from gameui.game import Game, default_actions


@pytest.fixture(scope="module")
def world():
    return generate_world(WorldConfig.preset("pocket", seed=7))


@pytest.fixture()
def game(world):
    return Game(world)


def test_party_starts_on_dry_ground(game):
    assert game.walkable(game.x, game.y)
    tx, ty = game.tile_xy
    assert not game.world.fields["ocean"][ty, tx]
    assert len(game.party) == 6


def test_moving_takes_time_and_stops_at_water(game):
    start, minutes = (game.x, game.y), game.minutes
    moved = sum(game.move(dx, dy) for dx, dy in ((1, 0), (0, 1), (-1, 0), (0, -1)))
    assert game.minutes == minutes + moved
    if moved == 4:
        assert (game.x, game.y) == start
    g, lx, ly = game.column(game.x + 1, game.y)
    g.water[lx, ly] = True
    try:
        assert not game.move(1, 0)
    finally:
        g.water[lx, ly] = False


def test_map_wraps_east_west(game):
    w = game.cfg.world_voxels_x
    assert game.wrap(w + 3) == 3 and game.wrap(-1) == w - 1
    assert game.describe(-1, game.y) == game.describe(w - 1, game.y)
    assert game.column(0, -1) is None and game.column(0, game.max_y + 1) is None


def test_every_action_runs_and_reports(game):
    for action in default_actions():
        before = len(game.log)
        action.run(game)
        assert len(game.log) > before, action.id
    assert game.mode == "local"            # "map" opened the world map, "travel" to the own tile closed it again


def test_gather_moves_a_plant_into_the_pack(game):
    col = game.column(game.x, game.y)
    plants = [(xy, p) for xy, p in col[0].plants.items() if p.kind in ("herb", "shrub") and not col[0].water[xy]]
    if not plants:
        pytest.skip("no herb in the start chunk")
    (lx, ly), plant = plants[0]
    s = game.cfg.chunk_size
    game.x, game.y = game.x // s * s + lx, game.y // s * s + ly
    carried = sum(i.qty for i in game.character.inventory)
    game.gather()
    assert sum(i.qty for i in game.character.inventory) == carried + 1
    assert game.plant_at(game.x, game.y) is None


def test_creatures_come_from_the_generated_cell(game, world):
    e = game.cfg.embark_size
    cell = game.cell_of(game.x, game.y)
    shown = game.creatures_in_cell(cell)
    area = world.area(cell[0] * e, cell[1] * e, e, e, level=game.cfg.start_level)
    assert set(shown) == {(c.x, c.y) for c in area.creatures if c.layer == 0}
    assert game.cell_levels == {cell: game.cfg.start_level}
    assert 1 <= game.danger_level() <= 20
    if shown:
        (gx, gy), creature = next(iter(shown.items()))
        assert game.creature_at(gx, gy) is creature
        assert creature.species.replace("_", " ") in game.describe(gx, gy)
        if game.walkable(gx, gy):
            game.x, game.y = gx, gy
            assert game.creatures_near(0)[0][3] is creature
            before = len(game.log)
            game.attack()
            assert creature.species.replace("_", " ") in game.log[before].lower() and game.battle is not None


def test_use_and_cast_change_the_character(game):
    fighter = game.party[0]
    game.selected_item = next(i for i, it in enumerate(fighter.inventory) if it.heal)
    fighter.hp = 10
    game.use()
    assert fighter.hp > 10
    game.active = next(i for i, c in enumerate(game.party) if any(s.heal for s in c.spells))
    healer = game.character
    game.selected_spell = next(i for i, s in enumerate(healer.spells) if s.heal)
    spell = healer.spells[game.selected_spell]
    points = healer.spell_points[spell.realm][0]
    game.cast()
    assert healer.spell_points[spell.realm][0] == points - spell.cost
    game.rest()
    assert all(c.hp == c.hp_max for c in game.party)


def test_travel_on_the_world_map(game, world):
    import numpy as np
    ys, xs = np.nonzero(~world.fields["ocean"] & (world.fields["water"] == 0))
    target = next((int(x), int(y)) for x, y in zip(xs, ys) if (x, y) != game.tile_xy)
    game.toggle_map()
    game.look_world(*target)
    game.travel()
    assert game.mode == "local" and game.tile_xy == target


def test_window_layout_and_drawing(game):
    pygame = pytest.importorskip("pygame")
    os.environ["SDL_VIDEODRIVER"] = "dummy"
    from gameui.app import TABS, App, layout

    r = layout(1280, 800)
    assert r["map"].w == 640 and r["map"].left == 0 and r["sheet"].left == 640
    assert r["actions"].top == r["map"].bottom and r["log"].top == r["map"].bottom
    app = App(game, (1280, 800))
    try:
        for tab in range(len(TABS)):
            for who in range(len(game.party)):
                app.tab, game.active = tab, who
                app.draw()
        app.click(app.map_area().center)                     # look at the party's own square
        assert game.cursor == (game.x, game.y)
        app.handle(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_m, mod=0))
        assert game.mode == "world"
        app.draw()
        app.click(app.map_area().center)
        assert game.world_cursor is not None
        app.handle(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_TAB, mod=0))
        assert app.tab == 0
        for zoom_step in (1, 1, 1, -1, -1, -1, -1, -1, -1):
            app.local.change_zoom(zoom_step)
            game.mode = "local"
            app.draw()
    finally:
        pygame.quit()


def _foes(world, species=("wolf", "giant_spider")):
    from worldgen.model import Creature
    out = []
    for k, key in enumerate(species):
        out += [Creature(key, "animal" if key == "wolf" else "monster", 3 + k, 10 + n, 20 + k, 170, 0, f"pack{k}") for n in range(2)]
    return out


def test_battle_takes_an_order_per_character_then_plays_the_round(game, world):
    from gameui import combat
    groups = combat.group_creatures(_foes(world))
    assert [g.species for g in groups] == ["giant_spider", "wolf"] and all(len(g.members) == 2 for g in groups)
    battle = combat.Battle(game.party, combat.PlaceholderEncounter(game.party, groups, seed=1))
    assert battle.current == 0 and combat.SPELL not in battle.verbs()      # the fighter has no spells
    assert battle.choose(combat.FIGHT) == [] and battle.pending is not None  # two groups: a target is asked for
    battle.back()
    assert battle.pending is None and battle.current == 0
    battle.choose(combat.FIGHT)
    assert battle.target(1) == [] and battle.orders[0].target == 1 and battle.current == 1
    battle.back()
    assert battle.current == 0
    events = []
    while not events:
        events = battle.choose(combat.PARRY)
    assert battle.encounter.round == 1 and battle.orders == {}
    assert sum("parries" in e for e in events) >= 1


def test_a_fight_ends_and_the_slain_leave_the_map(game, world):
    from gameui import combat
    shown = game.creatures_in_cell(game.cell_of(game.x, game.y))
    hostile = next((c for c in shown.values() if game.hostile(c) and game.walkable(c.x, c.y)), None)
    if hostile is None:
        pytest.skip("no hostile creature in the start cell")
    game.x, game.y = hostile.x, hostile.y
    for c in game.party:
        c.hp = c.hp_max = 500
    game.attack()
    battle = game.battle
    assert battle is not None and not game.move(1, 0)
    for _ in range(400):
        if battle.state != combat.ONGOING:
            break
        game.battle_events(battle.choose(combat.FIGHT) or (battle.target(battle.live_groups()[0]) if battle.pending else []))
    assert battle.state == combat.WON
    assert game.creature_at(hostile.x, hostile.y) is None
    assert all(c.xp > 0 for c in game.party)
    game.end_battle()
    assert game.battle is None


def test_combat_screen_draws_and_takes_keys(game, world):
    pygame = pytest.importorskip("pygame")
    os.environ["SDL_VIDEODRIVER"] = "dummy"
    from gameui import combat
    from gameui.app import App

    groups = combat.group_creatures(_foes(world, ("wolf", "giant_spider", "zombie", "bubbly_slime")))
    game.battle = combat.Battle(game.party, combat.PlaceholderEncounter(game.party, groups, seed=2))
    app = App(game, (1280, 800))
    try:
        app.draw()
        key = lambda k: app.handle(pygame.event.Event(pygame.KEYDOWN, key=k, mod=0))
        key(pygame.K_f)
        assert game.battle.pending is not None
        app.draw()
        app.click(app.battleview.group_rects[0][0].center)      # pick a group by clicking it
        assert game.battle.pending is None and len(game.battle.orders) == 1
        key(pygame.K_BACKSPACE)
        assert game.battle.orders == {}
        for _ in range(len(game.party)):
            key(pygame.K_p)
        assert game.battle.encounter.round == 1
        app.draw()
        for m in (m for g in groups for m in g.members):
            m.hp = 0
        game.battle.encounter.state = combat.WON
        game.battle_events([])
        app.draw()
        key(pygame.K_RETURN)
        assert game.battle is None
        app.draw()
    finally:
        pygame.quit()
