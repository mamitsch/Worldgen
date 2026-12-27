"""The UI: game state without pygame, and the window drawn headless."""
import os

import numpy as np
import pytest

from worldgen import WorldConfig, generate_world, rpg
from worldgen.model import Creature
from gameui import combat
from gameui.creation import Creation
from gameui.game import Game, default_actions


@pytest.fixture(scope="module")
def world():
    return generate_world(WorldConfig.preset("pocket", seed=7))


@pytest.fixture()
def game(world):
    return Game(world)


@pytest.fixture(autouse=True)
def saves(tmp_path, monkeypatch):
    """No test writes into the saves of whoever runs it."""
    monkeypatch.setenv("WORLDGEN_SAVES", str(tmp_path / "saves"))
    return tmp_path / "saves"


def _foes(*species):
    """Placed creatures at their species' own level, two of each."""
    from worldgen.data import fauna
    return [Creature(key, fauna.BY_KEY[key].kind, fauna.BY_KEY[key].level, 10 + n, 20 + k, 170, 0, f"pack{k}")
            for k, key in enumerate(species) for n in range(2)]


def _key(pygame, app, key, text=""):
    app.handle(pygame.event.Event(pygame.KEYDOWN, key=key, mod=0, unicode=text))


# ------------------------------------------------------------------ map ----
def test_party_starts_on_dry_ground_in_the_middle_of_its_cell(game):
    assert game.walkable(game.x, game.y)
    tx, ty = game.tile_xy
    assert not game.world.fields["ocean"][ty, tx]
    assert len(game.party) == 6 and [c.name for c in game.party] == [m.name for m in game.rpg.members]
    assert game.danger_level() < float(game.world.fields["wild_level"][ty, tx]) + 0.5


def test_moving_takes_time_and_stops_at_water(game):
    game.grace = 99                                    # no encounters in this test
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


def test_map_actions_run_and_report(game):
    for action in default_actions():
        if action.id in ("attack", "rest", "town", "craft"):      # these can open another screen; they have their own tests
            continue
        before = len(game.log)
        action.run(game)
        assert len(game.log) > before, action.id
    assert game.mode == "local"            # "map" opened the world map, "travel" to the own tile closed it again


def test_gather_puts_a_plant_into_the_pack(game):
    from worldgen.model import Plant
    g, lx, ly = game.column(game.x, game.y)
    g.plants[(lx, ly)] = Plant("fern", "herb", game.x, game.y, int(g.surface[lx, ly]) + 1)   # whatever the seed grew here
    game.gather()
    assert sum(i.qty for i in game.character.inventory if i.kind == "plant") == 1
    assert game.plant_at(game.x, game.y) is None
    g.plants[(lx + 1, ly)] = Plant("oak", "tree", game.x + 1, game.y, int(g.surface[lx, ly]) + 1)
    game.x += 1
    game.gather()
    assert game.plant_at(game.x, game.y) is None and dict(rpg.materials(game.rpg))[rpg.ITEM_BY_KEY["wood"]] >= 3      # felled


def test_supplies_are_shown_gathered_and_eaten(game, world):
    from worldgen.model import Plant
    from worldgen.play import supplies
    assert supplies.portions(game.rpg) == 12 and game.camp_hint() == "R · 2x"      # what a new party sets out with
    g, lx, ly = game.column(game.x, game.y)
    g.plants[(lx, ly)] = Plant("blueberry", "shrub", game.x, game.y, int(g.surface[lx, ly]) + 1)
    before = game.minutes
    game.gather()
    assert supplies.portions(game.rpg) == 13 and game.minutes == before + 30 and game.plant_at(game.x, game.y) is None
    game.rest()
    assert supplies.portions(game.rpg) == 7 and any("6 portions of supplies" in line for line in game.log)
    game.end_battle() if game.battle is None else _beat(game)
    supplies.eat(game.rpg, 99)
    assert game.camp_hint() == "R · none" and game.supplies_text() == "none"
    _road(game, world, 14)
    note, fine = game.route_note()
    assert "the party has 0" in note and not fine
    supplies.outfit(game.rpg, 5)
    assert "the party has 30" in game.route_note()[0]


def test_creatures_come_from_the_generated_cell_and_then_roam(game, world):
    e = game.cfg.embark_size
    cell = game.cell_of(game.x, game.y)
    shown = game.creatures_in_cell(cell)
    area = world.area(cell[0] * e, cell[1] * e, e, e, level=game.cfg.start_level, haven=game.frontier.haven)
    assert set(shown) == {(c.x, c.y) for c in area.creatures if c.layer == 0}
    assert game.cell_levels == {cell: game.cfg.start_level}
    if shown:
        (gx, gy), creature = next(iter(shown.items()))
        assert game.creature_at(gx, gy).uid == creature.uid
        assert creature.species.replace("_", " ") in game.describe(gx, gy)
    before = {c.uid: (c.x, c.y) for c in game.sim.creatures(layer=0)}
    game.grace = 10 ** 6
    for _ in range(30):
        game.wait()
    after = {c.uid: (c.x, c.y) for c in game.sim.creatures(layer=0)}
    assert game.minutes == 8 * 60 + 300 and game.clock.phase == "day"
    assert sum(after.get(uid) != xy for uid, xy in before.items()) > 0       # the simulation moved them
    assert (game.x, game.y) not in game.creatures_in_cell(cell)              # nothing steps onto the party


def test_far_cells_go_to_sleep(game):
    from gameui.game import ACTIVE_CELLS
    home = game.cell_of(game.x, game.y)
    game.creatures_in_cell(home)
    for k in range(1, ACTIVE_CELLS + 1):
        game.creatures_in_cell((home[0] + k, home[1]))
    assert len(game.frontier.awake) == ACTIVE_CELLS == len(game.sim.cells) and game.frontier.is_awake(home)


def _road(game, world, least):
    """A goal at least so many hours away that can be reached on foot, picked on the world map."""
    from worldgen.play import TravelError, plan_route

    x0, y0 = game.tile_xy
    for r in range(1, 12):
        for tx, ty in ((x0 + r, y0), (x0 - r, y0), (x0, y0 + r), (x0, y0 - r)):
            tx %= world.config.width
            if not 0 <= ty < world.config.height:
                continue
            try:
                if plan_route(world, (x0, y0), (tx, ty)).hours < least:
                    continue
            except TravelError:
                continue
            game.toggle_map()
            game.look_world(tx, ty)
            return tx, ty
    raise AssertionError("no road from here")


def _beat(game):
    """Win the running fight without dice."""
    for g in game.battle.groups:
        for m in g.members:
            m.hp = 0
            m.add_condition("dead", 9999)
    while game.battle.state == "ongoing":
        game.battle_events(game.battle.play())
    game.end_battle()


def test_travel_on_the_world_map(game, world, monkeypatch):
    for m in game.rpg.members:
        m.max_hp = m.hp = 500
    arrived = []
    monkeypatch.setattr(game.book, "arrive", lambda x, y: arrived.append((x, y)))
    target, start = _road(game, world, 14), game.minutes
    assert "hours on foot" in game.route_note()[0]
    game.travel()
    halts = 0
    while game.journey is not None:                          # every fight on the way is won
        assert game.battle is not None and not game.settled
        _beat(game)
        assert game.mode == "world" and game.busy and not game.move(1, 0)
        halts += 1
        assert halts < 40
        game.travel()
    assert game.mode == "local" and game.tile_xy == target and game.frontier.here is not None and game.settled
    assert game.minutes - start >= 14 * 60
    assert arrived == [target]                                # counts as a visit


def test_the_sea_cannot_be_crossed_on_foot(game, world):
    ys, xs = np.nonzero(world.fields["ocean"])
    here, before = game.tile_xy, game.minutes
    game.toggle_map()
    game.look_world(int(xs[0]), int(ys[0]))
    note, fine = game.route_note()
    assert "ship" in note and not fine
    game.travel()
    assert game.journey is None and game.tile_xy == here and game.minutes == before


@pytest.mark.parametrize("lost", [False, True])
def test_a_journey_can_end_on_the_way(game, world, monkeypatch, lost):
    """Meeting something on the road stops the party; it can heal, walk on, or stay there. A defeat ends the journey."""
    pygame = pytest.importorskip("pygame")
    os.environ["SDL_VIDEODRIVER"] = "dummy"
    from worldgen.play import Journey
    from gameui.app import App

    monkeypatch.setattr(Journey, "chance", lambda self, tile=None: 100.0)
    app = App(game, (1280, 800))
    try:
        _road(game, world, 14)
        app.draw()
        _key(pygame, app, pygame.K_t)
        assert game.battle is not None and game.journey is not None
        app.draw()
        if lost:
            for m in game.rpg.members:
                m.hp = 0
                m.add_condition("dead", 9999)
            while game.battle.state == "ongoing":
                game.battle_events(game.battle.play())
            game.end_battle()
            assert game.over and game.journey is None
            app.draw()
            assert app.dialog.must
            return
        else:
            _beat(game)
            app.draw()
            _key(pygame, app, pygame.K_ESCAPE)
            assert app.dialog is not None
            _key(pygame, app, pygame.K_ESCAPE)
            _key(pygame, app, pygame.K_x)
        assert game.journey is None and game.mode == "local" and game.frontier.here is not None and game.settled
        app.draw()
    finally:
        pygame.quit()


def test_camping_passes_the_night_and_may_be_ambushed(game):
    for m in game.rpg.members:
        m.stamina = 1
    start = game.minutes
    game.rest()
    if game.battle is None:
        assert game.minutes == start + 8 * 60 and all(m.stamina > 1 for m in game.rpg.members)
    else:                                                # the watch was overrun, at whatever hour
        assert "Ambush" in " ".join(game.log) and game.battle.groups and game.minutes < start + 8 * 60


def _carried(member) -> int:
    """Pieces in the pack; ammunition and thrown weapons are stacks."""
    return sum(row["count"] for row in member.sheet()["inventory"])


def test_town_inn_and_shops(game):
    assert game.town_here() is not None                      # the party starts in a settlement
    game.open_town()
    town = game.town
    assert town is not None and game.busy and not game.move(1, 0)
    for m in game.rpg.members:
        m.hp, m.gold = 1, 500
    evening = game.minutes
    game.stay("room")
    assert all(m.hp == m.max_hp for m in game.rpg.members) and game.minutes > evening
    assert game.party_gold() < 6 * 500
    shop = town.shops[0]
    game.town_service = shop.id
    buyer = game.member
    row = next(r for r in shop.listing(buyer) if r["affordable"] and r["usable"] and r["pieces"] == 1)   # single stones resell for nothing
    gold, carried = game.party_gold(), _carried(buyer)
    game.trade(row["key"])
    assert game.party_gold() == gold - row["price"] and _carried(buyer) > carried
    game.town_selling = True
    offer = next(r for r in shop.buying(buyer) if r["key"] == row["key"])
    gold = game.party_gold()
    game.trade(row["key"])
    assert game.party_gold() == gold + offer["offer"]
    game.leave_town()
    assert game.town is None and not game.busy


# ---------------------------------------------------------------- party ----
def test_sheets_show_the_rules_characters(game):
    for shown, member in zip(game.party, game.rpg.members):
        assert (shown.hp, shown.hp_max, shown.level, shown.gold) == (member.hp, member.max_hp, member.level, member.gold)
        assert len(shown.spells) == len(member.spells)
        assert sum(i.equipped for i in shown.inventory) == sum(1 for it in member.equipment.values() if it)


def test_use_equips_and_rest_and_cast_go_through_the_rules(game):
    fighter = game.rpg.members[0]
    game.selected_item = next(i for i, it in enumerate(game.character.inventory) if it.equipped and it.slot == "Weapon")
    game.use()
    assert fighter.equipment["weapon"] is None
    game.selected_item = next(i for i, it in enumerate(game.character.inventory) if it.slot == "Weapon")
    game.use()
    assert fighter.equipment["weapon"] is not None
    game.active = next(i for i, c in enumerate(game.party) if any(s.target == "ally" for s in c.spells))
    game.refresh()
    healer = game.member
    game.selected_spell = next(i for i, s in enumerate(game.character.spells) if s.target == "ally")
    spell = rpg.SPELL_BY_KEY[game.character.spells[game.selected_spell].key]
    points = healer.spell_points(spell.realm)
    game.cast()
    assert healer.spell_points(spell.realm) == points - spell.cost
    game.open_town()
    game.stay("room")
    assert healer.spell_points(spell.realm) == points


def test_potions_work_outside_combat_and_bombs_do_not(game):
    m = game.rpg.members[0]
    m.give("heal_potion")
    m.give("fire_bomb")
    game.refresh()
    m.hp = 1
    game.selected_item = next(i for i, it in enumerate(game.character.inventory) if it.key == "heal_potion")
    game.use()
    assert m.hp > 1 and not any(it.key == "heal_potion" for it in m.inventory)
    game.selected_item = next(i for i, it in enumerate(game.character.inventory) if it.key == "fire_bomb")
    game.use()
    assert any(it.key == "fire_bomb" for it in m.inventory)       # refused, with the reason in the log


def test_creation_follows_the_rules(world):
    game = Game(world, create=True)
    c = game.creation
    assert game.party == [] and game.busy and not game.move(1, 0) and not game.begin_adventure()
    c.set_race("elf")
    c.bonus = 6
    c._fit_class()
    assert "samurai" not in c.eligible() and not c.set_class("samurai") and c.set_class("mage")
    assert all(c.value(a) >= rpg.CLASS_BY_KEY["mage"].requirements.get(a, 0) for a in rpg.ATTRIBUTES if a != "kar")
    left = c.remaining
    c.add("spd", 1)
    assert c.remaining == left - 1 and c.value("spd") == c.minimum("spd") + 1
    for _ in range(40):
        c.add("int", 1)
    assert c.remaining == 0
    c.add("spd", -1)
    c.add("spd", -1)
    assert c.extra["spd"] == 0
    c.name = "Ysolde"
    made = c.create()
    assert made is not None and made.cls_key == "mage" and made.attributes["int"] == c.base("int") + (made.attributes["int"] - c.base("int"))
    c.name = "Ysolde"
    assert c.create() is None                           # the name is taken
    c.fill()
    assert c.full and len({m.name for m in c.members}) == 6
    assert game.begin_adventure() and game.creation is None and len(game.party) == 6
    # next the party picks its starting place on the world map
    assert game.choosing and game.busy and not game.can_save and game.mode == "world"
    sea = next((x, y) for y, x in np.argwhere(world.fields["ocean"]).tolist())
    game.look_world(*sea)
    assert not game.settle() and game.choosing
    game.look_world(*world.starts[-1])
    assert game.settle() and not game.busy and game.tile_xy == world.starts[-1] and game.mode == "local"
    assert game.danger_level() == game.cfg.start_level and len(game.frontier.explored) == 1
    assert game.world.sites[game.book.last_visit] is game.site_here(*world.starts[-1]) and game.settled
    given = Game(world, create=True, start_tile=world.starts[0])
    given.creation.fill()
    assert given.begin_adventure() and not given.choosing and not given.busy


def test_level_up_is_taken_on_its_own_screen(game):
    game.active = next(i for i, m in enumerate(game.rpg.members) if m.cls.spellbooks)
    game.refresh()
    m = game.member
    game.open_levelup()
    assert game.levelup is None                         # not enough experience yet
    m.gain_xp(m.xp_next, auto=False)
    game.refresh()
    assert m.level == 1 and game.character.owes_choices
    game.open_levelup()
    assert m.level == 2 and game.levelup is not None and game.busy
    skill = next(s for s in game.character.skills if s.trainable and s.studied and s.obstacle)
    points = m.skill_points
    game.train(skill.key)
    assert m.skill_points == points - 1 and m.skill(skill.key) == min(skill.cap, skill.value + 3)
    if m.spell_picks and m.learnable_spells():
        known = len(m.spells)
        game.learn(m.learnable_spells()[0].key)
        assert len(m.spells) == known + 1
    game.close_levelup()
    assert game.levelup is None
    if m.skill_points:
        game.open_levelup()                             # the rest can be spent later
        assert game.levelup is not None and m.level == 2


# --------------------------------------------------------------- combat ----
def test_battle_takes_an_order_per_character_then_plays_the_round(game):
    battle = combat.Battle(game.rpg, _foes("wolf", "giant_spider"), seed=1)
    assert [g.species for g in battle.groups] == ["wolf", "giant_spider"] and all(len(g.members) == 2 for g in battle.groups)
    assert battle.current == 0 and combat.SPELL not in battle.verbs() and combat.BERSERK in battle.verbs()
    assert battle.choose(combat.SPELL) and battle.orders == {}            # a refusal with a reason, no order
    assert battle.choose(combat.PARRY) == [] and battle.current == 1
    battle.back()
    assert battle.current == 0
    events = []
    while battle.round == 0:
        events = battle.choose(combat.PARRY)
    assert battle.orders == {} and sum("parries" in e for e in events) >= 1 and battle.current is not None


def test_spell_orders_ask_for_power_and_target(game):
    battle = combat.Battle(game.rpg, _foes("wolf", "giant_spider"), seed=1)
    aimed = ("one", "group", "groupN")
    i = next(i for i, c in enumerate(game.party) if any(s.target in aimed for s in c.spells))
    for _ in range(i):
        battle.choose(combat.PARRY)
    spell = rpg.SPELL_BY_KEY[next(s.key for s in game.party[i].spells if s.target in aimed)]
    assert battle.choose(combat.SPELL, spell="no_such_spell") and battle.pending is None
    battle.choose(combat.SPELL, spell=spell.key)
    assert battle.pending is not None and battle.pending.ask == "group"   # power 1 is all a beginner has
    battle.target(battle.groups[1].index)
    label, order = battle.orders[i]
    assert spell.name in label and isinstance(order, rpg.Cast) and order.target in battle.groups[1].members


def test_no_more_than_two_packs_join_a_fight(game, monkeypatch):
    from dataclasses import replace
    from types import SimpleNamespace
    foes = [SimpleNamespace(uid=100 * g + i, group=f"land:{g}:0", species="wolf", level=3, x=game.x + 1, y=game.y, z=0, attacks=True)
            for g in range(4) for i in range(8)]
    monkeypatch.setattr(game, "creatures_near", lambda radius: [(1.0 + c.uid / 1000, 1, 0, c) for c in foes])
    met, calmed = [], []
    monkeypatch.setattr(game, "fight", lambda sources, *a, **kw: met.extend(sources))
    monkeypatch.setattr(game.sim, "forget", lambda uids: calmed.extend(uids))
    game.start_battle(foes[8])                                          # of the second pack
    assert met[0] is foes[8] and len(met) == game.sim.config.join_foes == 12
    assert [c.group for c in met].count("land:1:0") == 8 and {c.group for c in met} == {"land:1:0", "land:0:0"}
    assert sorted(calmed + [c.uid for c in met]) == [c.uid for c in foes]      # the others let the party go
    monkeypatch.setattr(game.sim, "config", replace(game.sim.config, join_packs=99, join_foes=99))
    met.clear()
    game.start_battle(foes[8])
    assert len(met) == 32


def test_a_fight_ends_and_the_slain_leave_the_map(game):
    near = game.creatures_near(150)
    foe = next(c for _d, _dx, _dy, c in near if c.level <= 3)
    for m in game.rpg.members:
        m.max_hp = m.hp = 500
    game.start_battle(foe)
    battle = game.battle
    assert battle is not None and game.busy and not game.move(1, 0)
    assert foe.uid in {c.uid for c in battle.sources.values()}
    assert game.active == battle.current
    for _ in range(600):
        if battle.state != combat.ONGOING:
            break
        verb = combat.FIGHT if combat.FIGHT in battle.verbs() else combat.PARRY
        events = battle.choose(verb)
        if battle.pending is not None:
            events = battle.target(battle.pending.groups[0])
        game.battle_events(events)
    assert battle.state == combat.WON
    assert foe.uid not in {c.uid for c in game.sim.creatures()}
    assert all(m.xp > 0 and m.level == 1 for m in game.rpg.members)      # levels wait for the level-up screen
    game.end_battle()
    assert game.battle is None and not game.busy


def test_the_run_button_tells_the_chance_and_who_follows(game):
    battle = combat.Battle(game.rpg, _foes("wolf", "bubbly_slime"), seed=1)
    everyone = battle.run_chance()
    assert "hunted by: wolf" in battle.run_note() and everyone == battle.enc.flee_chance()
    battle.choose(combat.PARRY)
    assert battle.run_chance() == max(5, everyone - battle.enc.rules.flee_rearguard)
    assert "nobody" in combat.Battle(game.rpg, _foes("deer"), seed=1).run_note()


def test_enter_repeats_the_orders_of_the_last_round(game):
    party = game.rpg
    battle = combat.Battle(party, _foes("ogre", "ogre", "wolf"), seed=3)
    battle.choose(combat.PARRY)
    caster = next(i for i, m in enumerate(party.members) if any(s.hostile for s in m.castable()))
    while battle.current != caster:
        battle.choose(combat.PARRY)
    spell = next(s for s in party.members[caster].castable() if s.hostile and s.key in {o["key"] for o in battle.options()["spells"]})
    battle.choose(combat.SPELL, spell=spell.key)
    if battle.pending is not None and battle.pending.ask == "power":
        battle.power(1)
    if battle.pending is not None:
        battle.target(battle.pending.groups[0])
    assert battle.repeat() and not battle.orders and battle.habits[caster][:2] == (combat.SPELL, spell.key)
    for _ in range(60):                                   # and so on to the end, whatever happens
        if battle.state != combat.ONGOING:
            break
        before = battle.round
        battle.repeat()
        assert battle.pending is None and not battle.orders and (battle.round > before or battle.state != combat.ONGOING)
    assert battle.state != combat.ONGOING


def test_one_key_lets_everybody_run(game):
    battle = combat.Battle(game.rpg, _foes("wolf"), seed=1)
    battle.choose(combat.PARRY)
    before = battle.round
    assert battle.run_all() and not battle.orders and (battle.state != combat.ONGOING or battle.round > before)



def test_hunters_stay_on_the_trail_after_an_escape_and_find_the_camp(game):
    from worldgen.data.behavior import nature_of
    prey = next(c for c in game.sim.creatures(layer=0) if c.species in fauna_land() and abs(c.x - game.x) + abs(c.y - game.y) > 6)
    a = game.sim._a
    i = int(np.nonzero(a["uid"] == prey.uid)[0][0])
    a["sp"][i], a["lv"][i], a["pack"][i] = game.sim._sp_ix["wolf"], 0, game.sim._pack("test:wolf")
    wolf = next(c for c in game.sim.creatures() if c.uid == prey.uid)
    assert wolf.species == "wolf" and nature_of("wolf") == "hunter" and not game.followers()
    game.fight([wolf])
    foe = game.battle.enc.monsters.actors[0]
    foe.hp = max(1, foe.max_hp // 2)
    game.battle.enc.winner = "fled"
    game.battle_events([])
    game.end_battle()
    a["gx"][i], a["gy"][i] = game.x + 5, game.y
    pack, = game.followers()
    assert pack.uids == [wolf.uid] and 0.4 < pack.creatures[0].hurt < 0.7 and "on your trail" in " ".join(game.log)
    assert game.camp_hint() == "hunted"
    before = game.minutes
    game.rest()
    assert game.battle is not None and game.minutes == before and game.battle.enc.monsters.actors[0].hp < foe.max_hp
    game.battle.enc.winner = "fled"
    game.battle_events([])
    game.end_battle()


def fauna_land():
    from worldgen.data import fauna
    return {c.key for c in fauna.FAUNA if c.medium == fauna.LAND}

# --------------------------------------------------------------- window ----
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
        _key(pygame, app, pygame.K_m)
        assert game.mode == "world"
        app.draw()
        app.click(app.map_area().center)
        assert game.world_cursor is not None
        _key(pygame, app, pygame.K_TAB)
        assert app.tab == 0
        for zoom_step in (1, 1, 1, -1, -1, -1, -1, -1, -1):
            app.local.change_zoom(zoom_step)
            game.mode = "local"
            app.draw()
    finally:
        pygame.quit()


def test_combat_screen_draws_and_takes_keys(game):
    pygame = pytest.importorskip("pygame")
    os.environ["SDL_VIDEODRIVER"] = "dummy"
    from gameui.app import App

    game.battle = combat.Battle(game.rpg, _foes("wolf", "giant_spider", "zombie", "bubbly_slime"), seed=2)
    game.battle_events([])
    app = App(game, (1280, 800))
    try:
        app.draw()
        _key(pygame, app, pygame.K_p)
        assert len(game.battle.orders) == 1 and game.active == 1
        _key(pygame, app, pygame.K_BACKSPACE)
        assert game.battle.orders == {} and game.active == 0
        app.draw()
        while game.battle.round == 0:
            _key(pygame, app, pygame.K_p)
            app.draw()
        for m in game.battle.enc.monsters.actors:
            m.hp = 1
        for _ in range(200):
            if game.battle.state != combat.ONGOING:
                break
            _key(pygame, app, pygame.K_f if combat.FIGHT in game.battle.verbs() else pygame.K_p)
            app.draw()
            if game.battle.pending is not None:
                box = next(b for b, i in app.battleview.group_rects if i in game.battle.pending.groups)
                app.click(box.center)                    # pick a group by clicking it
        assert game.battle.state == combat.WON
        app.draw()
        _key(pygame, app, pygame.K_RETURN)
        assert game.battle is None
        app.draw()
    finally:
        pygame.quit()


def test_town_screen_draws_and_trades_by_click(game):
    pygame = pytest.importorskip("pygame")
    os.environ["SDL_VIDEODRIVER"] = "dummy"
    from gameui.app import App

    app = App(game, (1280, 800))
    try:
        _key(pygame, app, pygame.K_n)
        assert game.town is not None
        app.draw()
        for m in game.rpg.members:
            m.gold = 500
        shop = game.town.shops[0]
        game.town_service = shop.id
        app.draw()
        row = next(r for r in shop.listing(game.member) if r["affordable"] and r["usable"])
        carried = _carried(game.member)
        game.trade(row["key"])
        game.town_selling = True
        app.draw()
        assert _carried(game.member) > carried
        game.clock.advance(14 * 60)                      # night: the map is drawn dimmed afterwards
        _key(pygame, app, pygame.K_ESCAPE)
        assert game.town is None and app.running
        app.draw()
    finally:
        pygame.quit()


def test_creation_and_level_up_screens(world):
    pygame = pytest.importorskip("pygame")
    os.environ["SDL_VIDEODRIVER"] = "dummy"
    from gameui.app import App

    game = Game(world, create=True)
    app = App(game, (1280, 800))
    try:
        app.draw()
        game.creation.name = ""
        for ch in "Mira":
            _key(pygame, app, ord(ch.lower()), ch)
        assert game.creation.name == "Mira"
        _key(pygame, app, pygame.K_F2)
        _key(pygame, app, pygame.K_RETURN)
        assert [m.name for m in game.creation.members] == ["Mira"]
        app.draw()
        _key(pygame, app, pygame.K_F3)
        app.draw()
        _key(pygame, app, pygame.K_F5)
        assert game.creation is None and len(game.party) == 6 and game.choosing
        app.draw()
        _key(pygame, app, pygame.K_o)                    # the land instead of the danger zones, and back
        assert not app.worldmap.danger
        app.draw()
        _key(pygame, app, pygame.K_o)
        _key(pygame, app, pygame.K_TAB)
        assert game.world_cursor == world.starts[1]
        _key(pygame, app, pygame.K_RETURN)
        assert not game.choosing and game.tile_xy == world.starts[1]
        app.draw()
        m = game.rpg.members[0]
        m.gain_xp(m.xp_next, auto=False)
        _key(pygame, app, pygame.K_v)
        assert game.levelup is not None and m.level == 2
        app.draw()
        _key(pygame, app, pygame.K_RETURN)
        assert game.levelup is None
        app.draw()
    finally:
        pygame.quit()


def test_ammunition_stacks_show_and_load(game):
    from worldgen import rpg

    archer = next(i for i, c in enumerate(game.party) if c.ammo)
    game.active = archer
    c, m = game.character, game.member
    stack = next(i for i, it in enumerate(c.inventory) if it.kind == "ammo")
    assert c.inventory[stack].qty > 1 and str(c.inventory[stack].qty) in c.ammo
    other = next(it for it in rpg.items_of(("ammo",)) if it.ammo == rpg.ITEM_BY_KEY[c.inventory[stack].key].ammo
                 and it.key != c.inventory[stack].key)
    m.give(other.key, 5)
    game.refresh()
    game.selected_item = next(i for i, it in enumerate(game.character.inventory) if it.key == other.key)
    game.use()
    loaded = [it for it in game.character.inventory if it.loaded]
    assert [it.key for it in loaded] == [other.key] and other.name in game.character.ammo


def test_mana_potion_and_cursed_items_outside_combat(game):
    from worldgen import rpg

    caster = next(i for i, c in enumerate(game.party) if any(top for _cur, top in c.spell_points.values()))
    game.active = caster
    m = game.member
    realm = next(r for r, (_cur, top) in game.character.spell_points.items() if top)
    m.sp[realm.lower()][0] = 0
    game.refresh()
    before = game.character.spell_points[realm][0]
    m.give("mana_potion")
    game.refresh()
    game.selected_item = next(i for i, it in enumerate(game.character.inventory) if it.key == "mana_potion")
    assert game.character.inventory[game.selected_item].usable
    game.use()
    assert not any(it.key == "mana_potion" for it in game.character.inventory)
    assert game.character.spell_points[realm][0] > before == 0

    cursed = next((it for it in rpg.ITEM_BY_KEY.values() if it.cursed and it.slot and m.can_use(it)), None)
    if cursed is not None:
        m.give(cursed.key)
        m.equip(cursed.key)
        game.refresh()
        game.selected_item = next(i for i, it in enumerate(game.character.inventory) if it.key == cursed.key)
        game.use()                                             # tries to take it off
        assert any(it.key == cursed.key and it.equipped and it.cursed for it in game.character.inventory)


def test_battle_offers_weapon_switch_and_lists_spoils(game):
    from gameui import combat

    archer = next(i for i, c in enumerate(game.party) if c.ammo)
    game.fight(_foes("kobold"))
    b = game.battle
    while b.current is not None and b.current < archer:
        b.choose(combat.PARRY)
    assert b.current == archer and combat.SWITCH in b.verbs()
    b.choose(combat.SWITCH)
    assert b.orders[archer][0].startswith("Ready ")
    for _ in range(200):
        if b.state != combat.ONGOING:
            break
        game.battle_events(b.play())
    assert b.state != combat.ONGOING
    if b.state == combat.WON:
        assert "experience each" in b.spoils()[0]


def test_settlement_is_on_the_map_and_buildings_are_entered_on_foot(game):
    town = game.town_here()
    here = game.building_at(game.x, game.y)
    assert town is not None and (here is None or here.kind == "yard")                # the party starts in the open ...
    assert max(abs(game.x - town.inn.position[0]), abs(game.y - town.inn.position[1])) < 40      # ... by the inn
    s = game.cfg.chunk_size
    assert any(st.role == "inn" for st in game.structures(town.inn.position[0] // s, town.inn.position[1] // s))
    ix, iy = town.inn.position[:2]
    assert "stands here" in game.describe(ix, iy) and town.inn.name in game.describe(ix, iy)
    for _ in range(60):                                         # walk to the inn's door
        if game.town is not None or game.battle is not None:
            break
        dx, dy = (ix > game.x) - (ix < game.x), (iy > game.y) - (iy < game.y)
        assert game.move(dx, dy) or game.battle is not None
    if game.battle is None:
        assert game.town is town and game.town_service == "inn" and game.inside == "inn"
        game.leave_town()
        assert game.town is None and game.move(0, 0) and game.town is None       # standing inside does not reopen it


def test_walking_into_a_new_cell_calculates_it(game):
    side = game.cfg.embark_size * game.cfg.chunk_size
    home = game.cell_of(game.x, game.y)
    assert game.cell_levels[home] == game.cfg.start_level
    game.grace = 10 ** 6
    x0, y0 = game.x, game.y                               # a straight way out of the cell, from the start or a little beside it
    step, game.x, game.y = next(
        (d, x, y) for x in range(x0, x0 + 60, 6) for y in range(y0, y0 + 60, 6) for d in ((1, 0), (-1, 0), (0, 1), (0, -1))
        if game.cell_of(x, y) == home and all(game.walkable(x + d[0] * k, y + d[1] * k) for k in range(side)))
    for _ in range(side):
        game.grace = 10 ** 6
        if game.cell_of(game.x, game.y) != home or game.busy:
            break
        game.move(*step)
    if game.busy:
        pytest.skip("something came in the way")
    cell = game.frontier.cell_of(game.x, game.y)
    assert cell != home and any(r.cell == cell for r in game.frontier.explored)
    assert any("unexplored" in line or "enters" in line for line in game.log[-3:])
    assert game.cell_levels[cell] == 0 and game.danger_level() >= game.cfg.start_level      # it follows its zone


def _to_stone(game, stone):
    """Put the party next to a stone, as if it had walked there."""
    game.x, game.y = game.wrap(stone.position[0] - 1), stone.position[1]
    game.crossed()
    game.feel_stones()


def _wild_stone(game):
    H, W = game.world.shape
    found = (game.stones.in_tile(x, y) for y in range(H) for x in range(W) if game.stones.has_stone(x, y))
    return next(s for s in found if s is not None and s.wild)


def test_waystones_are_touched_and_lead_back(game):
    home = game.stones.in_tile(*game.tile_xy)
    assert list(game.stones.touched) == [home.id]                   # known from the start
    wild = _wild_stone(game)
    game.x, game.y = game.wrap(wild.position[0] - 30), wild.position[1]
    game.feel_stones()
    game.feel_stones()
    assert sum("hum" in line for line in game.log) == 1 and "east" in game.log[-1] and wild.id not in game.stones.touched
    assert game.stone_here() is None and not game.can_save
    _to_stone(game, wild)
    assert wild.id in game.stones.touched and "touches" in game.log[-1] and game.can_save
    assert wild.name in game.describe(*wild.position)
    game.step_up()
    assert game.stone is wild and game.busy and not game.move(1, 0) and game.can_save
    for m in game.rpg.members:
        m.gold = 500
    row = next(r for r in game.stone_rows() if r["id"] == home.id)
    gold, clock = game.party_gold(), game.minutes
    game.leap(home.id)
    assert game.stone is None and not game.busy and game.tile_xy == home.tile and (game.x, game.y) == home.position
    assert game.party_gold() == gold - row["toll"] and game.minutes == clock + 10
    game.step_up()                                                  # in a settlement: the town screen, at its stone
    assert game.town is not None and game.town_service == "stone" and [r["id"] for r in game.stone_rows() if r["known"]] == [wild.id]
    for m in game.rpg.members:
        m.gold = 0
    game.leap(wild.id)
    assert "toll" in game.log[-1] and game.tile_xy == home.tile


def test_waystone_screens_draw_and_save(game):
    pygame = pytest.importorskip("pygame")
    os.environ["SDL_VIDEODRIVER"] = "dummy"
    from gameui import save
    from gameui.app import App

    app = App(game, (1280, 800))
    try:
        home, wild = game.stones.in_tile(*game.tile_xy), _wild_stone(game)
        _to_stone(game, wild)
        app.draw()
        _key(pygame, app, pygame.K_e)
        app.draw()
        assert game.stone is wild
        _key(pygame, app, pygame.K_F5)
        assert save.path_for(game).is_file() and save.load(save.path_for(game), game.world).stones.touched == game.stones.touched
        _key(pygame, app, pygame.K_ESCAPE)
        assert game.stone is None and app.dialog is None
        _to_stone(game, home)
        _key(pygame, app, pygame.K_e)
        app.draw()
        assert game.town_service == "stone"
        _key(pygame, app, pygame.K_ESCAPE)
        _key(pygame, app, pygame.K_m)
        app.draw()                                               # touched stones on the world map
    finally:
        pygame.quit()


def _at_entrance(game):
    """Put the party on the nearest dungeon entrance and go in."""
    site, _dx, _dy = game.nearest_dungeon()
    game.x, game.y = game.dungeons.entrance(site)
    game.enter_dungeon()
    return site


def test_dungeon_is_entered_explored_and_left(game):
    game.enter_dungeon()                                       # not at an entrance yet: says where one is
    assert game.delve is not None or "nearest" in game.log[-1]
    site = _at_entrance(game) if game.delve is None else game.entrance_here()
    assert game.delve is not None and not game.busy
    d, clock = game.delve, game.minutes
    x, y = game.x, game.y
    step = next(s for s in ((1, 0), (-1, 0), (0, 1), (0, -1)) if d.passable(d.pos[0] + s[0], d.pos[1] + s[1]))
    assert game.move(*step) and (game.x, game.y) == (x, y) and game.minutes > clock
    game.toggle_map()
    game.open_town()
    assert game.mode == "local" and game.town is None          # the surface is out of reach
    game.search()
    if game.battle is None:
        game.delve_walk(*d.floor.up)
    if game.battle is None:
        assert d.pos == d.floor.up and "ascend" in d.actions()
        game.delve_do("ascend")
        assert game.delve is None and (game.x, game.y) == game.dungeons.entrance(site)


def _dungeon_fight(game):
    _at_entrance(game)
    d = game.delve
    game.delve_notes(d._start_fight(next(iter(d.floor.packs.values()))))
    assert game.battle is not None and game.battle.indoors and game.busy
    return d


def test_dungeon_fight_victory_leaves_the_levels_to_the_player(game):
    from gameui import combat

    d = _dungeon_fight(game)
    levels, xp = [m.level for m in game.rpg.members], [m.xp for m in game.rpg.members]
    for m in game.rpg.members:
        m.hp = m.max_hp = 500
    for _ in range(300):
        if game.battle.state != combat.ONGOING:
            break
        game.battle_events(game.battle.play())
    assert game.battle.state == combat.WON and d.fight is None
    assert [m.level for m in game.rpg.members] == levels and [m.xp for m in game.rpg.members] > xp
    game.end_battle()
    assert game.delve is d and not game.busy


def _lose(game):
    """Have the monsters of the running fight win it."""
    from gameui import combat

    for m in game.rpg.members:
        m.hp = 1
    for g in game.battle.enc.monsters.groups:
        for monster in g:
            monster.hp = monster.max_hp = 5000
    for _ in range(300):
        if game.battle.state != combat.ONGOING:
            break
        game.battle_events(game.battle.play())
    assert game.battle.state == combat.LOST
    game.end_battle()


def test_defeat_in_a_dungeon_is_the_end(game):
    d = _dungeon_fight(game)
    _lose(game)
    assert d.over == "defeat" and game.over and game.busy and not game.settled


def test_dungeon_screen_draws_and_takes_keys_and_clicks(game):
    pygame = pytest.importorskip("pygame")
    os.environ["SDL_VIDEODRIVER"] = "dummy"
    from gameui.app import App

    app = App(game, (1280, 800))
    app.first_person = False                              # this one is about the plan; tests/test_crawl.py has the other view
    try:
        game.x, game.y = game.dungeons.entrance(game.nearest_dungeon()[0])
        app.draw()
        _key(pygame, app, pygame.K_e)
        assert game.delve is not None
        for tab in range(5):
            app.tab = tab
            app.draw()
        d = game.delve
        start = d.pos
        t = app.delveview._tile
        to = next((start[0] + dx, start[1] + dy) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))
                  if d.passable(start[0] + dx, start[1] + dy))
        app.click((app.delveview._origin[0] + to[0] * t + t // 2, app.delveview._origin[1] + to[1] * t + t // 2))
        assert d.pos == to
        if game.battle is None:
            app.click((app.delveview._origin[0] + start[0] * t + t // 2, app.delveview._origin[1] + start[1] * t + t // 2))
            app.draw()
            _key(pygame, app, pygame.K_e)
            assert game.delve is None
        app.draw()
    finally:
        pygame.quit()


# ----------------------------------------------------- saving, quitting ----
def _same(a, b) -> bool:
    import json
    text = lambda v: json.dumps(v, sort_keys=True, default=lambda x: x.item())
    return text(a) == text(b)


def test_save_and_load_bring_everything_back(game, world):
    from gameui import save

    m = game.rpg.members[1]
    m.give("arrow", 7)
    m.give("mana_potion")
    m.gold, m.hp = 321, max(1, m.hp - 1)
    m.add_condition("poisoned", 5)
    game.gathered.add((game.x + 1, game.y))
    game.wait()
    shop = game.town_here().shops[0]
    game.open_town()
    game.town_service = shop.id
    game.trade(next(r for r in game.shelf() if r["affordable"])["key"])
    game.leave_town()
    game.x, game.y = game.dungeons.entrance(game.nearest_dungeon()[0])
    game.enter_dungeon()
    d = game.delve
    d.here.spent_traps.add((3, 3))
    path = save.save(game)
    back = save.load(path, world)
    assert (back.x, back.y, back.minutes, back.log) == (game.x, game.y, game.minutes, game.log)
    assert back.delve is not None and back.delve.pos == d.pos and (3, 3) in back.delve.here.spent_traps
    assert back.delve.party is back.rpg and not back.busy
    old, new = save.to_dict(game), save.to_dict(back)
    for part in ("party", "services", "stones", "dungeons", "game", "gathered"):
        assert _same(old[part], new[part]), part
    assert _same(old["frontier"]["cells"], new["frontier"]["cells"])
    uids = lambda st: sorted(u for a in [st["agents"]] + [c["agents"] for c in st["dormant"]] for u in a["uid"])
    assert uids(old["sim"]) == uids(new["sim"])
    twin = back.rpg.members[1]
    assert twin.count("arrow") == m.count("arrow") and twin.gold == m.gold and twin.has("poisoned")
    back.delve_do("ascend")
    assert back.delve is None and back.creatures_near(5) is not None      # the surface goes on


def test_every_party_has_its_own_save_and_a_strange_world_is_refused(game, world, saves):
    from gameui import save
    from gameui.game import Game

    path = save.save(game)
    save.save(game)
    assert len(list(saves.iterdir())) == 1
    os.utime(path, (1, 1))
    other = save.save(Game(world))
    assert other != path and save.newest() == other
    assert [r["path"] for r in save.listing(world)] == [other, path]
    data = save.read(path)
    data["fingerprint"] += 1
    with pytest.raises(save.SaveError):
        save.restore(data, world)
    path.write_bytes(b"broken")
    with pytest.raises(save.SaveError):
        save.read(path)
    assert [r["path"] for r in save.listing(world)] == [other]       # only what can be played is offered
    path.replace(path.with_name(f"{world.config.width}x{world.config.height}-seed{world.config.seed}.json.gz"))
    assert len(save.files(world.config)) == 2                        # the name of saves from before
    game.fight(_foes("kobold"))
    with pytest.raises(save.SaveError):
        save.to_dict(game)


def test_escape_asks_and_the_game_can_be_saved_and_loaded(game):
    pygame = pytest.importorskip("pygame")
    os.environ["SDL_VIDEODRIVER"] = "dummy"
    from gameui import save
    from gameui.app import App

    app = App(game, (1280, 800))
    try:
        _key(pygame, app, pygame.K_ESCAPE)
        app.draw()
        assert app.running and app.dialog is not None and len(app.hits) == 3
        x = game.x
        _key(pygame, app, pygame.K_RIGHT)                       # the question comes first
        assert game.x == x
        _key(pygame, app, pygame.K_ESCAPE)
        assert app.running and app.dialog is None
        game.open_town()
        _key(pygame, app, pygame.K_F5)
        assert save.path_for(game).exists()
        _key(pygame, app, pygame.K_ESCAPE)                      # leaves the town only
        assert app.dialog is None and game.town is None
        minutes = game.minutes
        game.wait()
        _key(pygame, app, pygame.K_F9)
        _key(pygame, app, pygame.K_RETURN)
        assert app.game is not game and app.game.minutes == minutes
        app.draw()
        _key(pygame, app, pygame.K_ESCAPE)
        _key(pygame, app, pygame.K_RETURN)                      # the way out keeps the place
        assert not app.running and save.pause_path(app.game).exists()
    finally:
        pygame.quit()


def test_shop_counts_the_gold_of_the_whole_party(game):
    game.open_town()
    game.town_service = game.town.shops[0].id
    for m in game.rpg.members:
        m.gold = 0
    assert not any(r["affordable"] for r in game.shelf())
    row = game.shelf()[0]
    game.rpg.members[2].gold = 200_000
    assert all(r["affordable"] for r in game.shelf())
    game.trade(row["key"])
    assert game.rpg.members[2].name in game.log[-1] and "chips in" in game.log[-1]


def test_town_opens_only_near_its_buildings(game):
    from gameui.game import TOWN_REACH

    assert game.town_in_reach
    home = game.x, game.y
    tile = game.tile_xy
    v = game.cfg.voxels_per_tile
    game.x, game.y = tile[0] * v + 2, tile[1] * v + 2           # the corner of the same world tile
    steps, _dx, _dy = game.town_distance()
    assert steps > TOWN_REACH
    game.open_town()
    assert game.town is None and str(steps) in game.log[-1]
    game.x, game.y = home
    game.open_town()
    assert game.town is not None


def test_temple_says_when_it_helps_for_less(game):
    pygame = pytest.importorskip("pygame")
    os.environ["SDL_VIDEODRIVER"] = "dummy"
    from gameui.app import App

    game.open_town()
    if game.town.temple is None:
        pytest.skip("no temple in the start town")
    game.rpg.members[3].hp = 0
    game.rpg.members[3].add_condition("dead", 9999)
    for m in game.rpg.members:
        m.gold = 0
    game.town_service = "temple"
    app = App(game, (1280, 800))
    try:
        shown, real = [], app.text
        app.text = lambda s, *a, **k: (shown.append(s), real(s, *a, **k))[1]
        app.draw()
        assert "free" in shown and any(s.startswith("for all you have, instead of") for s in shown)
    finally:
        pygame.quit()


def test_temple_raises_the_fallen(game):
    game.open_town()
    temple = game.town.temple
    if temple is None:
        pytest.skip("no temple in the start town")
    fallen = game.rpg.members[3]
    fallen.hp = 0
    fallen.add_condition("dead", 9999)
    for m in game.rpg.members:
        m.gold = 0
    game.town_service = "temple"
    assert temple.listing(game.rpg)[0]["charity"]
    game.clock.alms_after = game.clock.minutes + 1440             # the priests helped for less only lately
    game.raise_dead(3)
    assert not fallen.alive and "gold" in game.log[-1]            # cannot be paid
    game.rpg.members[0].gold = 1000
    price = temple.listing(game.rpg)[0]["price"]
    game.raise_dead(3)
    assert fallen.alive and game.party_gold() == 1000 - price
    gx, gy = temple.position[:2]
    if temple.position[2] == 0:
        assert game.service_at(gx, gy) == (game.town, "temple") and "Temple" in game.describe(gx, gy)


def test_defeat_is_the_end_and_a_save_goes_on(game, saves):
    """Lost on the surface: no way on, nothing is saved any more, and the player loads or begins anew."""
    pygame = pytest.importorskip("pygame")
    os.environ["SDL_VIDEODRIVER"] = "dummy"
    from gameui import save
    from gameui.app import App

    app = App(game, (1280, 800))
    try:
        app.first_save()                                         # where the party sets out
        path = save.path_for(game)
        first = path.read_bytes()
        minutes = game.minutes
        game.fight(_foes("wolf", "giant_spider"))
        _lose(game)
        assert game.over and not game.move(1, 0)
        game.rest()
        game.open_town()
        assert game.town is None and not app.save_here() and not app.write_save()
        app.first_save()
        with pytest.raises(save.SaveError):
            save.save(game)
        assert path.read_bytes() == first and len(list(saves.iterdir())) == 1
        app.draw()
        assert "fallen" in app.dialog.title and len(app.dialog.rows) == 1
        _key(pygame, app, pygame.K_ESCAPE)                       # no way around it
        assert app.dialog is not None and app.running
        _key(pygame, app, pygame.K_RETURN)
        assert app.game is not game and not app.game.over and app.game.minutes == minutes
        assert all(m.alive for m in app.game.rpg.members)
        app.draw()
        assert app.dialog is None
        # once more, now with a new party
        lost = app.game
        lost.fight(_foes("wolf"))
        _lose(lost)
        app.draw()
        _key(pygame, app, pygame.K_n)
        app.draw()
        assert app.game is not lost and app.game.creation is not None and app.dialog is None and path.exists()
    finally:
        pygame.quit()


def test_a_party_that_dies_without_a_fight_or_a_save_is_not_stuck(game):
    pygame = pytest.importorskip("pygame")
    os.environ["SDL_VIDEODRIVER"] = "dummy"
    from gameui.app import App

    app = App(game, (1280, 800))
    try:
        for m in game.rpg.members:
            m.hp = 0
            m.add_condition("dead", 9999)
        app.draw()
        assert game.over and app.dialog.must and [c[0] for c in app.dialog.choices] == ["New party", "Quit"]
        _key(pygame, app, pygame.K_q)
        assert not app.running
    finally:
        pygame.quit()


def test_only_waystones_save_the_game(game):
    pygame = pytest.importorskip("pygame")
    os.environ["SDL_VIDEODRIVER"] = "dummy"
    from gameui import save
    from gameui.app import App

    app = App(game, (1280, 800))
    try:
        game.x = game.wrap(game.x + 12)                          # away from the stone of the town
        assert game.stone_here() is None
        app.first_save()
        path = save.path_for(game)
        before = path.read_bytes()
        _key(pygame, app, pygame.K_F5)
        assert path.read_bytes() == before and "array stone" in game.log[-1]
        for m in game.rpg.members:
            m.max_hp = m.hp = 500
        game.rest()                                              # neither a camp saves ...
        if game.battle is not None:
            _beat(game)
        game.open_town()
        game.stay(game.town.inn.listing(game.rpg)[0]["key"])     # ... nor a night at an inn
        assert path.read_bytes() == before
        _key(pygame, app, pygame.K_F5)                           # but in a town its stone is at hand
        assert path.read_bytes() != before and game.log[-1] == "Game saved."
        again = save.load(path, game.world)
        assert again.minutes == game.minutes and again.settled and not again.can_save      # stands outside again
        game.leave_town()
        game.x, game.y = game.dungeons.entrance(game.nearest_dungeon()[0])
        game.enter_dungeon()
        assert not game.can_save and game.can_pause
    finally:
        pygame.quit()


@pytest.mark.parametrize("where", ["land", "dungeon"])
def test_leaving_the_game_keeps_the_exact_place_once(game, saves, where):
    pygame = pytest.importorskip("pygame")
    os.environ["SDL_VIDEODRIVER"] = "dummy"
    from gameui import save
    from gameui.app import App

    app = App(game, (1280, 800))
    try:
        app.first_save()
        first = save.path_for(game).read_bytes()
        if where == "dungeon":
            game.x, game.y = game.dungeons.entrance(game.nearest_dungeon()[0])
            game.enter_dungeon()
        else:
            game.x = game.wrap(game.x + 9)
        _key(pygame, app, pygame.K_ESCAPE)
        app.draw()
        assert app.dialog.choices[0][0] == "Pause and quit"
        _key(pygame, app, pygame.K_RETURN)
        pause = save.pause_path(game)
        assert not app.running and pause.is_file() and save.path_for(game).read_bytes() == first
        os.utime(save.path_for(game), (1, 1))
        app = App(Game(game.world, create=True), (1280, 800))
        assert [r["paused"] for r in save.listing(game.world)] == [True, False]
        assert app.load_save(look_only=True) and pause.is_file()
        assert app.load_save() and not pause.exists()            # used up
        back = app.game
        assert (back.x, back.y, back.minutes) == (game.x, game.y, game.minutes) and (back.delve is None) == (where == "land")
        for m in back.rpg.members:
            m.hp = 0
            m.add_condition("dead", 9999)
        app.draw()
        assert back.over and len(app.dialog.rows) == 1           # after a defeat only the waystone's save is left
        _key(pygame, app, pygame.K_RETURN)
        assert app.game.minutes == back.minutes and app.game.delve is None and not app.game.over
    finally:
        pygame.quit()


def test_passing_over_a_pause_spends_it_and_a_fight_has_none(game, saves):
    pygame = pytest.importorskip("pygame")
    os.environ["SDL_VIDEODRIVER"] = "dummy"
    from gameui import save
    from gameui.app import App

    app = App(game, (1280, 800))
    try:
        app.first_save()
        save.pause(game)
        assert app.load_save(save.path_for(game)) and not save.pause_path(game).exists()
        app.game.fight(_foes("kobold"))
        app.handle(pygame.event.Event(pygame.QUIT))
        app.draw()
        assert "fight" in app.dialog.text and [c[0] for c in app.dialog.choices] == ["Quit", "Keep playing"]
        app.handle(pygame.event.Event(pygame.QUIT))
        assert not app.running and len(list(saves.iterdir())) == 1
    finally:
        pygame.quit()


def test_closing_the_window_twice_pauses(game):
    pygame = pytest.importorskip("pygame")
    os.environ["SDL_VIDEODRIVER"] = "dummy"
    from gameui import save
    from gameui.app import App

    app = App(game, (1280, 800))
    try:
        app.handle(pygame.event.Event(pygame.QUIT))
        app.handle(pygame.event.Event(pygame.QUIT))
        assert not app.running and save.pause_path(game).is_file()
        assert not save.load(save.pause_path(game), game.world).has_save       # so the first save is written after all
    finally:
        pygame.quit()


def test_a_save_from_before_the_waystones_keeps_its_portals(game, world):
    from gameui import save

    cities = [s for s in world.sites if s.rank == "city" and s.ruined is None][:2]
    data = save.to_dict(game)
    del data["stones"]
    data["portals"] = {"attuned": {str(s.id): 30 * k for k, s in enumerate(cities)}}
    back = save.restore(data, world)
    assert cities and back.stones.touched == {f"s{s.id}": 30 * k for k, s in enumerate(cities)}
    assert _same(save.to_dict(back)["stones"], {"touched": back.stones.touched})


def test_all_trophies_are_sold_at_once(game):
    from worldgen import rpg

    trophy = next(it for it in rpg.ITEM_BY_KEY.values() if it.kind == "trophy")
    game.open_town()
    game.town_service = next(sh.id for sh in game.town.shops if sh.kind == "general")
    assert not game.has_trophies
    game.rpg.members[0].give(trophy.key, 3)
    game.rpg.members[4].give(trophy.key, 2)
    gold = game.party_gold()
    assert game.has_trophies
    game.sell_trophies()
    assert not game.has_trophies and game.party_gold() > gold


def test_dungeon_asks_who_should_try_and_offers_its_spells(game):
    pygame = pytest.importorskip("pygame")
    os.environ["SDL_VIDEODRIVER"] = "dummy"
    from gameui.app import App
    from gameui.game import delve_actions

    app = App(game, (1280, 800))
    try:
        game.x, game.y = game.dungeons.entrance(game.nearest_dungeon()[0])
        sign = game.entrance_sign()
        assert "recommended" in sign["text"]
        app.draw()
        game.enter_dungeon()
        d = game.delve
        d.here.cleared.update(d.floor.packs)
        at, chest = next(iter(d.floor.chests.items()))
        d.pos = d.prev = at
        d._look()
        _key(pygame, app, pygame.K_i)
        assert game.delve_ask == "inspect chest"
        app.draw()
        rows = d.odds("inspect chest")
        shown = delve_actions(game)
        assert [a.label for a in shown] == [r["who"] for r in rows] + ["Back"]
        _key(pygame, app, pygame.K_ESCAPE)
        assert game.delve_ask is None and app.dialog is None and game.delve is d
        _key(pygame, app, pygame.K_i)
        lines = len(game.log)
        _key(pygame, app, pygame.K_RETURN)
        assert game.delve_ask is None and len(game.log) > lines
        caster = next(m for m in game.rpg.members if m.spells)
        from worldgen import rpg
        spell = rpg.SPELL_BY_KEY["detect_secret"]
        caster.spells.add(spell.key)
        caster.sp[spell.realm] = [50, 50]
        row = next((r for r in d.spells() if r["spell"] == spell.key and r["who"] == caster.name), None)
        if row is not None and game.delve is d:
            assert [a.hotkey for a in delve_actions(game) if a.id == "spell" and caster.name in a.hint] == ["t"]
            lines = len(game.log)
            _key(pygame, app, pygame.K_t)
            assert caster.sp[spell.realm][0] < 50
            assert sum(f"casts {spell.name}" in line for line in game.log[lines:]) == 1
        app.draw()
    finally:
        pygame.quit()


def test_town_buildings_below_the_ground_count(game, monkeypatch):
    """Some peoples build their inn underground; the party starts beside it and has to get in."""
    from dataclasses import replace

    town = game.town_here()
    real = game.world.structures(town.settlement)
    below = [replace(s, level=-1) if s.role == "inn" else s for s in real]
    far = [replace(s, x=s.x + 60) if s.kind == "building" and s.role != "inn" else s for s in below]
    monkeypatch.setattr(game.world, "structures", lambda site_id: far)
    game._town_gap = (None, None)
    assert game.town_in_reach
    game.open_town()
    assert game.town is not None


def test_the_land_ahead_is_prepared_without_being_known(game):
    f = game.frontier
    x0, _y0, x1, _y1 = f.rect(f.here)
    known, awake, minutes = set(f.records), list(f.awake), game.minutes
    game.x = x1 - 5
    east = f.cell_of(x1, game.y)
    waits = []
    game.on_wait = waits.append
    for _ in range(200):
        if not game.prepare():
            break
    assert not game._missing(east) and not game.prepare()
    assert set(f.records) == known and list(f.awake) == awake and game.minutes == minutes
    game.x = x1
    game.crossed()
    assert f.here == east and not waits                      # no pause worth a word


def test_a_stair_down_shows_the_level_of_the_next_floor(game):
    pygame = pytest.importorskip("pygame")
    os.environ["SDL_VIDEODRIVER"] = "dummy"
    from gameui.app import App

    app = App(game, (1280, 800))
    try:
        game.x, game.y = game.dungeons.entrance(game.nearest_dungeon()[0])
        game.enter_dungeon()
        notes = []
        app.map_note = lambda area, words, fine: notes.append((words, fine))
        app.draw()
        assert not notes
        d = game.delve
        d.here.cleared.update(d.floor.packs)
        d.pos = d.prev = d.floor.down
        d._look()
        app.draw()
        assert notes[0][0].startswith("Floor 2: recommended from level") and not notes[0][1]
    finally:
        pygame.quit()


def test_a_skill_tier_is_opened_on_the_level_up_screen(game):
    m = game.member
    key = next(k for k in ("sword", "axe", "bow", "mace_flail", "pole_staff") if m.may_learn(k))
    m.gain_xp(m.cls.xp_for_level(3), auto=False)
    while m.can_level_up:
        m.level_up(auto_train=False, auto_spells=False)
    m.skills[key], m.skill_points = 25, 6
    game.refresh()
    assert game.character.owes_choices
    game.open_levelup()
    game.train(key)
    row = next(s for s in game.character.skills if s.key == key)
    assert (row.tier, row.cap, m.skill_points) == ("Expert", 50, 1)
    game.train(key)                                     # the rest of the way is practice
    assert m.skill_points == 1 and m.skill(key) == 25


def test_a_version_of_a_skill_is_chosen_on_the_level_up_screen(game):
    from gameui.app import App
    m = game.member
    m.skills["sword"], m.tiers["sword"], m.skill_points, m.spell_picks = 60, 2, 0, 0
    game.refresh()
    if not m.may_learn("sword"):
        pytest.skip("the first member learns no sword")
    assert game.character.owes_choices
    game.open_levelup()
    assert game.levelup is not None
    app = App(game)
    app.draw()
    game.choose_branch("duelist")
    app.draw()
    assert m.branch("sword") == "duelist" and not game.character.owes_choices


def test_a_hidden_member_is_announced_before_the_first_round(game):
    seen = 0
    for m in game.rpg.members:
        if m.cls.key == "thief":
            m.skills["ninjutsu"] = 100
    for seed in range(10):
        b = combat.Battle(game.rpg, _foes("wolf"), seed=seed)
        seen += any("shadows" in t for t in b.opening())
        for m in game.rpg.members:
            m.conditions.clear()
    assert seen >= 5


def test_the_masters_of_a_city_teach_on_the_town_screen(game):
    from gameui.app import App
    m = game.member
    town = next(t for t in (game.book.at(s) for s in game.world.sites if s.ruined is None and s.rank) if t.school)
    key = next(k for k in town.school.skills if m.may_learn(k) and k not in ("firearms", "power_strike", "reflexion",
                                                                            "snake_speed", "eagle_eye", "mind_control"))
    m.highest_level, m.skills[key], m.tiers[key], m.skill_points, m.gold = 12, 75, 2, 20, 5000
    game.town, game.town_service = town, "school"
    game.refresh()
    app = App(game)
    app.draw()
    fee = town.school.price()                             # the masters look at the reputation of the party
    game.lesson(key)
    app.draw()
    assert m.skill_ceiling(key) == 100 and m.gold == 5000 - fee and 750 <= fee <= 1250
    game.town = None


def test_the_dao_is_chosen_on_the_level_up_screen_and_in_a_temple(game):
    from gameui.app import App
    m, app = game.member, App(game)
    m.highest_level = 4
    game.refresh()
    assert game.character.element_waits and game.character.owes_choices
    game.open_levelup()
    app.draw()
    game.follow("element", "earth")
    game.close_levelup()
    assert m.element == "earth" and not game.character.element_waits
    game.town = next(t for t in (game.book.at(s) for s in game.world.sites if s.ruined is None and s.rank) if t.temple)
    game.town_service = "temple"
    m.highest_level = 8
    game.refresh()
    app.draw()
    first = m.path_options()[0]
    game.follow("path", first.key)
    app.draw()
    assert game.character.path == first.name
    game.town = None


def test_the_pairings_are_shown_with_the_elements_and_fit(game):
    """The longest list, a monk's, has to end above the lower panels."""
    from gameui.app import App
    m = rpg.create_character("Li", "human", "monk", bonus=40, seed=1)
    m.highest_level = 4
    old, game.rpg.members[game.active] = game.member, m
    game.refresh()
    game.open_levelup()
    app, seen = App(game), []
    draw = app.text
    app.text = lambda s, *a, **k: (seen.append(s), draw(s, *a, **k))[1]
    app.draw()
    shown = " ".join(seen)
    assert "Iron Body: Mountain" in shown and "Severing Edge: Severance" in shown
    assert app.elements_end < 560                       # the note on a level gained needs up to 40 more
    game.close_levelup()
    game.rpg.members[game.active] = old
    game.refresh()


def test_the_level_up_screen_names_the_trial(game):
    from gameui.app import App
    m, app = game.member, App(game)
    m.highest_level, m.skill_points = 20, 40
    m.element, m.path = "metal", "blade"
    m.skills["sword"], m.tiers["sword"] = 100, rpg.GRANDMASTER
    game.refresh()
    assert "Sharpness" in game.character.higher_hint
    assert "meditate in its hall. Dungeon of " in game.trial_hint("sword")
    game.open_levelup()
    app.draw()
    m.insights.add("legendary:sword")
    game.train("sword")
    game.refresh()
    assert game.character.higher_dao == "Sharpness" and "Legendary" in " ".join(str(x) for x in game.log[-3:])
    app.draw()
    game.close_levelup()


def test_a_long_note_on_the_map_is_wrapped_not_cut(game):
    pygame = pytest.importorskip("pygame")
    os.environ["SDL_VIDEODRIVER"] = "dummy"
    from gameui.app import App

    app = App(game, (1280, 800))
    try:
        shown, real = [], app.text
        app.text = lambda s, *a, **k: (shown.append(s), real(s, *a, **k))[1]
        words = " ".join(["The walls are smooth with resin, and something clicks in the dark."] * 3)
        area = app.map_area()
        app.map_note(area, words, True)
        assert len(shown) > 1 and " ".join(shown) == words
        assert all(app.fonts["body"].size(line)[0] <= area.w - 16 for line in shown)
    finally:
        pygame.quit()


def test_a_party_may_be_as_small_as_one(world):
    game = Game(world, create=True)
    c = game.creation
    assert not game.begin_adventure() and "One to six" in c.advice
    c.name = "Solveig"
    assert c.create() is not None and "Alone" in c.advice
    c.fill()
    assert "full party" in c.advice
    while len(c.members) > 2:
        c.dismiss(len(c.members) - 1)
    game.active = 5
    game.refresh()
    assert "each of 2 gets 3 times" in c.advice and len(game.party) == 2 and game.active == 1
    c.dismiss(1)
    c.dismiss(7)
    assert [m.name for m in c.members] == ["Solveig"] and game.begin_adventure()
    assert game.settle() and [m.name for m in game.party] and len(game.rpg.members) == 1


def test_a_stair_leads_into_a_shop_below_the_ground():
    from gameui.app import App
    world = generate_world(WorldConfig.preset("smaller", seed=7))
    site = next(s for s in world.sites if s.ruined is None and any(st.kind == "entrance" and st.role == "inn" for st in world.structures(s.id)))
    stair = next(st for st in world.structures(site.id) if st.kind == "entrance" and st.role == "inn")
    game = Game(world, start_tile=(site.x, site.y))
    game.x, game.y, game.grace = stair.x - 1, stair.y + 1, 99
    app = App(game)
    app.draw()
    assert game.service_at(stair.x, stair.y + 1)[1] == "inn"
    game.move(1, 0)
    assert game.town is not None and game.town_service == "inn"


def test_finds_without_room_lie_there_until_picked_up(game, tmp_path):
    from gameui import save
    for m in game.rpg.members:
        m.give("dagger", m.space.free)
    rpg.hand_out(game.rpg.members, rpg.ITEM_BY_KEY["long_sword"])
    game.refresh()
    assert [(it.key, n) for it, n in game.on_ground()] == [("long_sword", 1)]
    game.pick_up()
    assert "full" in game.log[-1] and game.on_ground()
    again = save.load(save.save(game, tmp_path / "pile.json.gz"), game.world)
    assert again.on_ground() == game.on_ground()
    game.rpg.members[0].take("dagger", 1)
    game.pick_up()
    assert "Jian" in game.log[-1] and not game.on_ground()


# ---------------------------------------------------- packs and spellbooks ----
def _window(game, tab, size=(1280, 800)):
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    pygame = pytest.importorskip("pygame")
    from gameui.app import TABS, App
    app = App(game, size)
    app.tab = TABS.index(tab)
    app.draw()
    return pygame, app


def _shown(app, pick) -> set:
    """Rows of the list in the sheet that a click can reach right now."""
    out = set()
    for rect, run in app.hits:
        if app.rects["sheet"].contains(rect) and rect.h == 22:
            run(rect.center)
            out.add(pick())
    return out


@pytest.mark.parametrize("size", [(1280, 800), (960, 600)])
def test_every_row_of_a_full_pack_and_spellbook_can_be_reached(game, size):
    game.active = 4
    m = game.member
    for key in list(rpg.ITEM_BY_KEY)[:60]:
        m.give(key)
    m.spells = list(rpg.SPELL_BY_KEY)[:50] if isinstance(m.spells, list) else type(m.spells)(list(rpg.SPELL_BY_KEY)[:50])
    game.refresh()
    for tab, what, rows in (("Inventory", "selected_item", len(game.character.inventory)), ("Spellbook", "selected_spell", len(game.character.spells))):
        pygame, app = _window(game, tab, size)
        assert rows > 40
        seen = set()
        for _ in range(rows + 10):                      # by wheel, without touching the choice
            app.draw()
            seen |= _shown(app, lambda: getattr(game, what))
            app.sheet_scroll += 1
            app._sheet_seen = (app.tab, id(game.member), getattr(game, what), app._sheet_seen[3], app._sheet_seen[4])
        assert seen == set(range(rows))
        walked, shift = set(), pygame.KMOD_SHIFT
        place = (game.x, game.y)
        for key in [pygame.K_UP] * (rows + 1) + [pygame.K_DOWN] * (rows + 1):
            app.handle(pygame.event.Event(pygame.KEYDOWN, key=key, mod=shift, unicode=""))
            app.draw()
            now = getattr(game, what)
            walked.add(now)
        assert walked == set(range(rows)) and (game.x, game.y) == place
        now = getattr(game, what)
        assert now in _shown(app, lambda: getattr(game, what))    # the choice stays in sight


def test_wheel_scrolls_the_pack_and_arrows_pick_in_battle(game, monkeypatch):
    game.fight(_foes("wolf"))
    game.member.give("heal_potion", 1)
    for key in list(rpg.ITEM_BY_KEY)[:40]:
        game.member.give(key)
    game.refresh()
    pygame, app = _window(game, "Inventory")
    row = game.selected_item
    _key(pygame, app, pygame.K_DOWN)
    assert game.selected_item == row + 1
    app.draw()
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: app.rects["sheet"].center)
    app.handle(pygame.event.Event(pygame.MOUSEWHEEL, y=-2, x=0))
    app.draw()
    assert app.sheet_scroll == 6 and game.selected_item == row + 1


def test_everybody_keeps_their_own_spell(game):
    casters = [i for i, c in enumerate(game.party) if len(c.spells) > 1][:2]
    picked = {}
    for i in casters:
        game.active = i
        game.selected_spell = len(game.character.spells) - 1
        picked[i] = game.character.spells[-1].key
    for i in casters:
        game.active = i
        assert game.character.spells[game.selected_spell].key == picked[i]


def test_things_are_handed_over_and_dropped(game):
    pygame, app = _window(game, "Inventory")
    a, b = game.rpg.members[:2]
    for m in (a, b):
        m.ammo.pop("arrow", None)
    a.give("arrow", 20)
    game.refresh()
    game.selected_item = next(i for i, it in enumerate(game.character.inventory) if it.key == "arrow")
    shift = lambda key: app.handle(pygame.event.Event(pygame.KEYDOWN, key=key, mod=pygame.KMOD_SHIFT, unicode=""))
    shift(pygame.K_g)
    app.draw()
    _key(pygame, app, pygame.K_2)                        # half of them
    app.draw()
    _key(pygame, app, pygame.K_1)                        # to the second in line: the giver is not listed
    assert (a.count("arrow"), b.count("arrow")) == (10, 10)
    game.selected_item = next(i for i, it in enumerate(game.character.inventory) if it.key == "arrow")
    shift(pygame.K_d)
    _key(pygame, app, pygame.K_RETURN)
    _key(pygame, app, pygame.K_ESCAPE)
    assert a.count("arrow") == 10                        # kept after all
    shift(pygame.K_d)
    _key(pygame, app, pygame.K_RETURN)
    _key(pygame, app, pygame.K_RETURN)
    assert a.count("arrow") == 0 and "leaves" in game.log[-1]


def test_worn_cursed_and_mixed_things_change_hands_by_the_rules(game):
    a, b = game.rpg.members[:2]
    worn = a.equipment["weapon"]
    before = b.count(worn)
    game.refresh()
    assert game.give_to(1, worn.key, 1) and a.equipment["weapon"] is None and b.count(worn) == before + 1
    cursed = next(it for it in rpg.ITEMS if it.cursed and it.slot and a.can_use(it))
    a.give(cursed)
    a.equip(cursed)
    game.refresh()
    assert not game.give_to(1, cursed.key, 1) and not game.drop(cursed.key, 1) and cursed in a.cursed_items
    a.give("iron_ore", 7)
    a.give("healing_herb", 3)
    game.refresh()
    assert game.give_to(1, "") and (a.count("iron_ore"), b.count("iron_ore"), b.count("healing_herb")) == (0, 7, 3)
    b.hp = 0
    b.add_condition("dead", 9999)
    a.give("heal_potion")
    game.refresh()
    held = a.count("heal_potion")
    assert not game.give_to(1, "heal_potion", 1) and a.count("heal_potion") == held
    game.active = 1                                      # the packs of the fallen can be emptied
    game.refresh()
    assert game.give_to(0, "iron_ore") and a.count("iron_ore") == 7
    game.fight(_foes("wolf"))
    assert not game.drop("iron_ore")


def test_crafting_asks_for_whom_and_before_a_rune_is_lost(game):
    from worldgen.rpg import crafts
    game.open_workshop()
    shop = game.workshop
    pygame, app = _window(game, "Inventory")
    r = next(r for r in crafts.recipes("leatherworking", 1) if r.gear)
    shop.open("leatherworking")
    smith = game.member
    smith.skills["leatherworking"] = 100
    for key, n in r.needs:
        smith.give(key, n)
    shop.show(1)
    shop.pick(shop.rows().index(r))
    game.refresh()
    before = [m.count(r.item) for m in game.rpg.members]
    for tries in range(8):
        for key, n in r.needs:
            smith.give(key, n)
        _key(pygame, app, pygame.K_RETURN)
        assert app.dialog is not None and app.dialog.title == "Who is it for?"
        app.draw()
        _key(pygame, app, pygame.K_6)
        if "takes it" in game.log[-1]:
            break
    assert game.rpg.members[5].name + " takes it" in game.log[-1]
    from worldgen.rpg import forge
    piece = forge.remake(rpg.ITEM_BY_KEY["long_sword"], rune="might", rank=1)
    grace = next(q for q in crafts.recipes("enchanting") if q.change[:2] == ("rune", "grace"))
    higher = next(q for q in crafts.recipes("enchanting") if q.change == ("rune", "might", 2))
    assert crafts.rune_lost(grace, piece) == "of Might" and crafts.rune_lost(higher, piece) is None


def _walled_town(world):
    return next(s for s in world.sites if s.ruined is None and s.rank in ("town", "city")
                and any(st.kind == "wall" for st in world.structures(s.id)))


def test_town_walls_block_and_gates_let_through():
    world = generate_world(WorldConfig.preset("smaller", seed=2))
    site = _walled_town(world)
    game = Game(world, start_tile=(site.x, site.y))
    assert game.gate_ahead(site.id) is None and game.town_in_reach      # a party that starts here is inside the wall
    sts = world.structures(site.id)
    gate = max((st for st in sts if st.kind == "gate"), key=lambda st: st.y)
    wall = next(st for st in sts if st.label == "curtain wall" and st.covers(gate.x - 6, gate.y))
    game.creature_at = lambda x, y: None
    game.x, game.y = gate.x - 6, wall.y + 1                # south of the wall
    assert game.walled(game.x, wall.y) and not game.walkable(game.x, wall.y)
    for dx in (-1, 0, 1):
        assert not game.move(dx, -1) and game.y == wall.y + 1
    assert "wall" in game.log[-1] and "gate is" in game.log[-1] and "steps east" in game.log[-1]
    assert not game.town_in_reach
    game.open_town()
    assert game.town is None and "behind its wall" in game.log[-1]
    game.x = gate.x
    assert game.move(0, -1) and game.move(0, -1) and game.gate_ahead(site.id) is None
    game.x, game.y = gate.x - 6, wall.y                    # an old saved game can leave the party on top of the wall
    assert game.move(0, 1) and game.y == wall.y + 1
    game.x, game.y = gate.x - 6, wall.y
    assert game.move(0, -1) and game.y == wall.y - 1


def test_ruined_walls_and_houses_do_not_block():
    world = generate_world(WorldConfig.preset("smaller", seed=3, courts=False))       # with a ruin that had walls
    ruin = next(s for s in world.sites if s.ruined is not None and any(st.kind == "wall" for st in world.structures(s.id)))
    game = Game(world)
    assert not any(game.walled(st.x, st.y) for st in world.structures(ruin.id) if st.kind == "wall")
    town = _walled_town(world)
    assert not any(game.walled(st.x + 1, st.y + 1) for st in world.structures(town.id) if st.kind == "building" and st.level == 0)


# ----------------------------------------------------- smaller faults of the playtest ----
def test_farms_and_mines_are_reached_beside_their_buildings(game, world):
    seen = 0
    for site in world.sites:
        if site.ruined is not None or site.kind not in ("farm", "mine") or not game.place_in_tile(site.x, site.y) or game.town_here():
            continue
        gap = game.buildings_gap()
        if gap is None:
            continue
        assert gap[1] <= 12, site.name
        seen += 1
        game.open_town()
        assert site.name in game.log[-1] and "no settlement" not in game.log[-1]
        if seen == 6:
            break
    assert seen


def test_the_forecast_of_nights_fits_the_road(game, world):
    from worldgen.play.travel import Route
    party = game.rpg
    for hours, nights in ((6, 0), (12, 0), (14, 0), (15, 1), (26, 1), (47, 3)):
        assert Route([(0, 0)], [hours]).nights == nights
    road = Route([(0, 0)], [10])
    game.clock.advance_to(17)                            # night falls after four hours
    assert road.nights == 0 and road.nights_from(game.clock) == 1 and road.supplies(party, game.clock) == 6
    game.clock.advance_to(23)
    assert road.nights_from(game.clock) == 1 and "1 night in camp" in road.describe(game.clock)


def test_the_sick_are_named_before_a_rest(game):
    pygame, app = _window(game, "Character")
    m = game.member
    m.hp = 3
    m.add_condition("diseased", 9999)
    game.grace = 99
    game.refresh()
    before = game.minutes
    _key(pygame, app, pygame.K_r)
    assert app.dialog is not None and m.name in app.dialog.text and game.minutes == before
    app.draw()
    _key(pygame, app, pygame.K_ESCAPE)
    assert app.dialog is None and game.minutes == before
    _key(pygame, app, pygame.K_r)
    _key(pygame, app, pygame.K_RETURN)
    assert game.minutes > before
    assert game.battle is not None or any(m.name in line and "cured" in line for line in game.log)


def test_an_early_bed_lasts_until_morning_and_healing_works_in_town(game):
    pygame, app = _window(game, "Spellbook")
    game.rpg.members[0].gold += 500
    game.enter(game.town_here(), "inn")
    game.clock.advance_to(16.5)
    app.ask_stay("room")
    assert "00:30" in app.dialog.text
    app.draw()
    day = game.clock.day
    _key(pygame, app, pygame.K_RETURN)
    assert game.clock.day == day + 1 and 6 <= game.clock.hour <= 8
    app.ask_stay("stable")                                 # by day there is nothing to ask
    assert app.dialog is None
    healer = next(i for i, c in enumerate(game.party) if any(s.key == "heal_wounds" for s in c.spells))
    game.active = healer
    game.selected_spell = next(i for i, s in enumerate(game.character.spells) if s.key == "heal_wounds")
    game.member.sp["divine"][0] = max(game.member.sp["divine"][0], 10)
    hurt = game.rpg.members[0]
    hurt.hp = 1
    game.refresh()
    _key(pygame, app, pygame.K_c)
    assert hurt.hp > 1 and game.town is not None


def test_words_and_names_of_ores():
    from worldgen.play import gather
    from worldgen.words import a, count, plural
    assert (a("eagle"), a("Orc"), a("wolf")) == ("an eagle", "an Orc", "a wolf")
    assert [plural(w) for w in ("Vorpal Bunny", "Dwarf", "wolf", "snowman", "Tiger Man", "lynx")] == \
        ["Vorpal Bunnies", "Dwarves", "wolves", "snowmen", "Tiger Men", "lynxes"]
    assert (count(1, "tile"), count(2, "tile")) == ("1 tile", "2 tiles")
    assert gather.signs_of("hematite") == "hematite (Iron Ore)" and gather.signs_of("brimstone") == "brimstone"
    assert "hematite" in gather.minerals_of("iron_ore")


def test_poison_wears_off_while_the_party_waits(game):
    m = game.rpg.members[0]
    m.add_condition("poisoned", 6)
    for _ in range(4):
        game.wait()
    assert not m.has("poisoned") and any("poison has left" in line for line in game.log)


def test_a_bag_is_bought_only_after_a_question(game):
    pygame, app = _window(game, "Inventory")
    game.open_town()
    game.town_service = next(s.id for s in game.town.shops if s.kind == "general")
    m = game.member
    m.gold = 50_000
    row = next(r for r in game.shelf() if r["key"] == "small_ore_bag")
    app.ask_bag(row)
    app.draw()
    _key(pygame, app, pygame.K_ESCAPE)
    assert m.gold == 50_000 and not m.space.special
    app.ask_bag(row)
    app.draw()
    _key(pygame, app, pygame.K_RETURN)
    assert m.gold == 50_000 - row["price"] and m.space.special == (("ore", 0, 15),)


def test_the_world_map_can_be_enlarged_and_moved_around_the_planet(game):
    from gameui.app import App
    app = App(game)
    game.mode, game.world_cursor = "world", None
    app.draw()
    m, W = app.worldmap, game.world.config.width
    whole = m._tile
    app.change_zoom(1)
    app.draw()
    assert m._tile > whole
    for _ in range(W):                                        # once around, and every click hits the tile that is drawn there
        app.step(-1, 0)
        app.draw()
        r = m._rect
        for pos in ((r.x + 4, r.y + 4), r.center, (r.right - 5, r.bottom - 5)):
            c = m.centre(*m.tile_at(pos))
            assert abs(c[0] - pos[0]) <= m._tile / 2 + 1 and abs(c[1] - pos[1]) <= m._tile / 2 + 1
    app.change_zoom(-1)
    app.draw()
    assert m._tile == whole
    game.mode = "local"


def test_torches_can_be_put_out_and_stay_out_in_a_save(game):
    from gameui import save
    from gameui.game import default_actions
    from worldgen.play import light
    toggle = next(a for a in default_actions() if a.id == "light")
    assert game.rpg.lit and game.light_hint == "0 · 60'" and game.light_text() == "torch, 60 min, 11 more"
    toggle.run(game)
    assert not game.rpg.lit and "puts out its light" in game.log[-1] and game.light_text() == "out, 11 torches packed"
    game.rpg.fuel = 17
    data = save.to_dict(game)
    back = save.restore(data, game.world).rpg
    assert (back.lit, back.lamp, back.fuel, light.have(back, "torch")) == (False, "torch", 17, 11)
    for key in ("lit", "lamp", "fuel"):
        del data[key]
    old = save.restore(data, game.world).rpg                      # older saves know of no torches and get their first ones
    assert old.lit and old.lamp == "torch" and light.have(old, "torch") == 22
    toggle.run(game)
    assert game.rpg.lit and game.rpg.fuel == 17 and light.have(game.rpg, "torch") == 11


def test_the_party_picks_its_light_from_the_pack_and_torches_burn_in_the_wild_at_night(game, monkeypatch):
    from worldgen.play import light
    game.rpg.members[0].give("glowstone")
    game.active, game.tab = 0, 0
    game.refresh()
    game.selected_item = next(i for i, it in enumerate(game.character.inventory) if it.key == "glowstone")
    game.use()
    assert game.rpg.lamp == "glowstone" and game.light_hint == "0 · stone" and "shines" in game.log[-1]
    light.kindle(game.rpg, "torch")
    left = game.rpg.fuel
    monkeypatch.setattr(game, "town_here", lambda: None)
    game.clock.minutes = 12 * 60
    game.pass_time(10)
    assert game.rpg.fuel == left                                  # nobody burns torches by day
    game.clock.minutes = 23 * 60
    game.pass_time(10)
    assert game.rpg.fuel == left - 10
