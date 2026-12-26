"""Town guards: who they are, how they fight a pack that follows the party, and what that does to its reputation."""
import json
from types import SimpleNamespace

import pytest

from worldgen import WorldConfig, generate_world
from worldgen.play import GameClock, Guards, ShopError, Strongholds, settlement_tier
from worldgen.play.guards import GUARD_RULES as RULES
from worldgen.stages.strongholds import strongholds
from gameui import save
from gameui.app import App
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
