"""Town guards: who they are, how they fight a pack that follows the party, and what that does to its reputation."""
import json
from types import SimpleNamespace

import numpy as np
import pytest

from worldgen import WorldConfig, generate_world
from worldgen.play import GameClock, Guards, ShopError, Strongholds, settlement_tier
from worldgen.sim import LifeSim
from worldgen.play.guards import GUARD_RULES as RULES
from worldgen.stages.strongholds import strongholds
from gameui import save
from gameui.game import Game

DAY = 24 * 60


@pytest.fixture(scope="module")
def world():
    return generate_world(WorldConfig.preset("pocket", seed=7))


@pytest.fixture(autouse=True)
def saves(tmp_path, monkeypatch):
    monkeypatch.setenv("WORLDGEN_SAVES", str(tmp_path / "saves"))


@pytest.fixture()
def guards(world):
    clock = GameClock()
    return Guards(world, clock, Strongholds(world, clock))


def _place(world, tier):
    return next(s for s in world.sites if settlement_tier(s) == tier and s.kind not in ("capital", "stronghold"))


def _pack(species, level, n):
    return [SimpleNamespace(uid=i, species=species, level=level) for i in range(n)]


def test_the_size_of_a_place_decides_over_number_and_level(world, guards):
    tiers = [t for t in (1, 2, 3) if any(settlement_tier(s) == t and s.kind not in ("capital", "stronghold") for s in world.sites)]
    assert [guards.full(_place(world, t).id) for t in tiers] == [5 * t for t in tiers]
    for t in tiers:
        s = _place(world, t)
        assert guards.level(s.id) - round(float(world.fields["wild_level"][s.y, s.x])) == dict(RULES.levels)[t]
    capital = next((s for s in world.sites if s.kind == "capital" and settlement_tier(s) == 3), None)
    assert capital is None or guards.full(capital.id) == 20
    farm = next(s for s in world.sites if settlement_tier(s) == 0)
    assert guards.full(farm.id) == 0 and guards.meet(farm.id, _pack("wolf", 3, 2)) is None


def test_a_weak_pack_costs_nothing(world, guards):
    site = _place(world, 1).id
    clash = guards.meet(site, _pack("wolf", 1, 1))
    assert clash.won and len(clash.slain) == 1 and clash.squads == 1
    assert not clash.killed and clash.change == 0 and guards.standing(site) == 0
    assert "squad of 5" in clash.log[0]


def test_squads_take_turns_and_every_loss_counts(world, guards):
    s = max((s for s in world.sites if s.kind != "stronghold"), key=lambda s: guards.full(s.id))
    clash = guards.meet(s.id, _pack("troll", 40, 6))
    assert not clash.won and clash.squads == guards.full(s.id) // 5 and clash.killed == guards.full(s.id)
    assert clash.left and all(0 <= clash.hurt[c.uid] < 1 for c in clash.left)
    assert clash.change == clash.killed * RULES.killed + clash.wounded * RULES.wounded + RULES.overrun
    assert guards.standing(s.id) == max(-100, clash.change) and guards.ready(s.id) == 0
    assert guards.meet(s.id, clash.left) is None                    # nobody is left
    with pytest.raises(ShopError, match="led monsters"):
        guards.admit(s.id)
    guards.clock.advance(3 * DAY)                                   # new guards come, and anger fades slowly
    assert guards.ready(s.id) == 6
    assert guards.standing(s.id) == max(-100, clash.change) + 3


def test_work_and_time_mend_a_bad_name(world, guards):
    site = _place(world, 1).id
    guards.change(site, RULES.closed)
    assert guards.refusal(site)
    guards.helped(site)
    guards.admit(site)
    assert guards.standing(site) == RULES.closed + RULES.helped
    guards.clock.advance(200 * DAY)
    assert guards.standing(site) == 0                               # never better than unknown by itself
    guards.helped(site)
    guards.clock.advance(200 * DAY)
    assert guards.standing(site) == RULES.helped


def test_a_stronghold_has_one_reputation(world, guards):
    s = strongholds(world)[0]
    guards.keeps.arrive((s.x, s.y))
    assert guards.full(s.id) == 10
    clash = guards.meet(s.id, _pack("troll", 45, 6))
    assert clash.change < 0 and guards.keeps.standing(s.id) == max(-100, clash.change) == guards.standing(s.id)
    assert guards.refusal(s.id) == guards.keeps.refusal(s.id)


def test_guards_survive_a_save(world, guards):
    site = _place(world, 1).id
    guards.meet(site, _pack("troll", 30, 4))
    again = Guards(world, guards.clock, guards.keeps)
    again.load(json.loads(json.dumps(guards.to_dict())))
    assert again.report(site) == guards.report(site)


# ------------------------------------------------------------- in the game ----
@pytest.fixture()
def trail(monkeypatch):
    """The packs that follow the party, set by the test. How a pack comes to follow it is tested in test_sim.py."""
    packs = []
    monkeypatch.setattr(LifeSim, "followers", lambda self: list(packs))
    return packs


def _follow(game, trail, species, level, n):
    """A pack right behind the party."""
    creatures = [SimpleNamespace(uid=10 ** 7 + i, species=species, level=level, x=game.x + 2, y=game.y) for i in range(n)]
    trail.append(SimpleNamespace(group="pack", creatures=creatures, distance=2.0))
    return creatures


def test_guards_come_when_a_pack_is_in_town(world, trail, monkeypatch):
    game = Game(world)
    site = game.town_here().settlement
    gone, driven, wounds = [], [], {}
    monkeypatch.setattr(game.sim, "remove", gone.append)
    monkeypatch.setattr(game.sim, "forget", driven.extend)
    monkeypatch.setattr(game.sim, "wound", wounds.__setitem__)
    game.open_town()
    assert game.town_around() is game.town
    pack = _follow(game, trail, "wolf", 1, 2)
    game.pass_time(1)
    assert sorted(gone + driven) == [c.uid for c in pack]
    assert any("followed the party into" in line for line in game.log)
    trail.clear()
    pack = _follow(game, trail, "troll", 40, 6)                     # too strong for any town
    game.pass_time(1)
    assert set(wounds) >= {c.uid for c in pack if c.uid not in gone} and game.guards.ready(site) == 0
    lines = len(game.log)
    game.pass_time(1)                                               # nobody is left: no second fight
    assert len(game.log) == lines
    gold = game.party_gold()
    game.stay("stable")
    assert "does not serve" in game.log[-1] and game.party_gold() == gold
    again = save.restore(json.loads(json.dumps(save.to_dict(game), default=lambda v: v.item())), world)
    assert again.guards.standing(site) == game.guards.standing(site) < RULES.closed


def test_no_guards_outside_of_a_town(world, trail):
    game = Game(world)
    game.x = game.wrap(game.x + 3000)
    _follow(game, trail, "wolf", 1, 2)
    game.pass_time(1)
    assert not game.guards.watches


def test_the_town_screen_shows_the_guard(world, monkeypatch):
    pygame = pytest.importorskip("pygame")
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    from gameui.app import App
    game = Game(world)
    app = App(game, (1280, 800))
    try:
        game.open_town()
        game.guards.change(game.town.settlement, -60)
        for service in ("guards", "inn", "quests", game.town.shops[0].id):
            game.town_service = service
            app.draw()
    finally:
        pygame.quit()


def test_a_hunter_that_was_run_from_comes_to_town_and_meets_the_guards(world):
    """The whole way: a real creature on the trail, no stand-in."""
    game = Game(world)
    town = game.town_here()
    assert game.town_around() is not None
    a, ground = game.sim._a, game._grounds[town.settlement]
    prey = [c for c in game.sim.creatures(layer=0)][:3]
    pack = [c.uid for c in prey]
    i = game.sim._pick(pack)
    a["sp"][i], a["lv"][i], a["pack"][i] = game.sim._sp_ix["wolf"], 0, game.sim._pack("test:wolf")
    a["dom"][i] = 0
    a["gx"][i], a["gy"][i] = ground[2] + 8 + np.arange(3), game.y       # outside, to the east
    game.sim.set_actors([(game.x, game.y, 0)])
    game.sim.follow(pack)
    assert game.followers()
    assert game.followers()[0].distance > 12
    for _ in range(150):
        game.pass_time(1)
        if game.guards.watches:
            break
    assert game.guards.watches[town.settlement].clashes == 1
    assert not game.followers() and any("3 wolves followed the party into" in line for line in game.log)
