"""Danger zones: tiers, hearts, starts, and what they mean for monsters, dungeons and experience."""
import random

import numpy as np
import pytest

from worldgen import WorldConfig, generate_world, rpg
from worldgen.data import fauna as A
from worldgen.dungeon import DungeonBook, dungeon_sites, site_dungeon, trials
from worldgen.dungeon.gen import site_floors, zone_level
from worldgen.export import danger_map
from worldgen.play import Frontier, plan_route, settlement_tier
from worldgen.play.rest import wandering_pack
from worldgen.rpg.rules import xp_share
from worldgen.sim import LifeSim
from worldgen.stages import danger, fauna

SEEDS = range(1, 9)


@pytest.fixture(scope="module")
def worlds():
    return {s: generate_world(WorldConfig.preset("smaller", seed=s)) for s in SEEDS}


@pytest.fixture(scope="module")
def world(worlds):
    return worlds[7]


def test_the_threat_about_doubles_with_every_tier():
    steps = [danger.threat(t + 1) / danger.threat(t) for t in range(1, danger.TIERS)]
    assert all(1.8 <= s <= 3.2 for s in steps), steps
    assert list(danger.LEVELS) == sorted(danger.LEVELS)
    assert [danger.tier_of(danger.level_of(t)) for t in range(1, 10)] == list(range(1, 10))
    # the deepest floor still fits under the highest level of a character
    assert danger.LEVELS[-1] + danger.max_floors(9) <= rpg.DEFAULT_RULES.max_level


@pytest.mark.parametrize("size", ["pocket", "smaller", "small"])
def test_every_world_has_what_a_game_needs(size):
    for seed in (1, 2, 3):
        w = generate_world(WorldConfig.preset(size, seed=seed))
        c = danger.check(w)
        if size != "pocket":                              # the smallest worlds have no room for the highest tiers
            assert c["ok"] and c["highest"] == 9, (size, seed, c["problems"])
        assert c["highest"] >= 5 and c["starts"] >= 3 and not {"starts", "wild"} & set(danger._faults(w)), (size, seed, c)
        f = w.fields
        assert np.allclose(f["wild_level"], np.array(danger.LEVELS)[f["danger"].astype(int) - 1])


def test_high_zones_are_rare_and_middling_ones_common(worlds):
    for seed, w in worlds.items():
        c = danger.check(w)
        land = sum(c["tiles"].values())
        share = {t: n / land for t, n in c["tiles"].items()}
        assert c["hearts"][9] == 1, seed
        assert 0 < share[8] + share[9] < 0.05 and share[7] + share[8] + share[9] < 0.10
        assert 0.15 < share[4] + share[5] + share[6] < 0.40
        assert share[1] + share[2] > 0.40


def test_the_way_to_a_heart_leads_through_weaker_land(worlds):
    for w in worlds.values():
        zones, land = w.fields["danger"].astype(int), ~w.fields["ocean"]
        H, W = zones.shape
        for x, y, tier in w.hearts:
            assert zones[y, x] == tier
            around = [zones[ny, nx % W] for ny in range(max(0, y - 1), min(H, y + 2)) for nx in (x - 1, x, x + 1)
                      if (nx % W, ny) != (x, y) and land[ny, nx % W]]
            assert not around or min(around) < tier


def test_starts_are_tame_towns_with_an_inn(worlds):
    for w in worlds.values():
        assert len(w.starts) >= danger.DANGER_RULES.min_starts and len(set(w.starts)) == len(w.starts)
        inns = {(s.x, s.y) for s in w.sites if settlement_tier(s) > 0}
        for x, y in w.starts:
            assert (x, y) in inns and w.fields["danger"][y, x] == 1
        for s in w.sites:                                        # nobody but garrisons lives in the worst country
            if settlement_tier(s) > 0 and s.kind != "stronghold":
                assert w.fields["danger"][s.y, s.x] <= 3
        assert danger_map(w).count("*") == len(w.starts)


def test_a_zone_limits_the_depth_of_its_dungeons(worlds):
    for w in worlds.values():
        hearts = {(x, y): t for x, y, t in w.hearts}
        under = {(s.x, s.y): s for s in dungeon_sites(w)}
        assert set(hearts) <= set(under)                         # every heart has a dungeon
        for at, s in under.items():
            tier, floors = int(w.fields["danger"][s.y, s.x]), site_floors(w, s)
            assert floors % 3 == 0 and 3 <= floors <= danger.max_floors(tier)
            if at in hearts:
                assert floors == danger.max_floors(tier)


def test_the_deepest_dungeon_can_be_built_and_read(world):
    x, y, tier = world.hearts[0]
    site = next(s for s in world.sites if (s.x, s.y) == (x, y))
    d = site_dungeon(world, site)
    assert tier == 9 and d.depth == 27 and d.floors[0].tier == 24 and d.floors[-1].tier == 50
    assert d.recommended(27) == rpg.DEFAULT_RULES.max_level and len(d.bosses) == 9
    assert d.entrance and DungeonBook(world).sign(site)["floors"] == 27
    assert not world.structures(site.id) or site.kind != "lair"


def test_trials_lie_where_masters_can_go(worlds):
    for w in worlds.values():
        for sid, tiers in trials(w).items():
            last = zone_level(w, w.sites[sid]) + site_floors(w, w.sites[sid])
            assert last <= 45 and ("legendary" not in tiers or last >= 16)


def test_monsters_of_deadly_land_are_elders_in_large_packs(world):
    orc, deer = A.BY_KEY["orc"], next(c for c in A.FAUNA if c.benign)
    assert fauna.individual_level(world.config, orc, 4) == orc.level < fauna.individual_level(world.config, orc, 23) == 21
    assert fauna.individual_level(world.config, deer, 23) == deer.level
    zones = world.fields["danger"]
    heads = {}
    for tier in (3, 9):
        y, x = next(t for t in np.argwhere(zones == tier).tolist()
                    if any(not A.BY_KEY[k].benign for k, _ in world.fauna(t[1], t[0])["land"]))
        packs = [wandering_pack(world, (x, y), danger.level_of(tier), False, random.Random(i)) for i in range(60)]
        packs = [p for p in packs if p]
        heads[tier] = np.mean([sum(c.level for c in p) for p in packs])
        if tier == 9:
            assert min(c.level for p in packs for c in p) >= 20
    assert heads[9] > 2.5 * heads[3]


def test_a_cell_in_a_deadly_zone_keeps_its_elders_in_the_simulation(world):
    x, y, _ = world.hearts[0]
    e, n = world.config.embark_size, world.config.region_tiles_per_world_tile
    a = world.area(x * n + 4, y * n + 4, e, e, level=0)
    elders = {(c.x, c.y, c.z): c.level for c in a.creatures if c.level != A.BY_KEY[c.species].level}
    assert elders
    sim = LifeSim(world)
    sim.activate(a.rx, a.ry, area=a)
    for s in (sim, LifeSim.restore(world, sim.state())):
        assert {(c.x, c.y, c.z): c.level for c in s.creatures()} == {(c.x, c.y, c.z): c.level for c in a.creatures}
    state = sim.state()
    del state["agents"]["lv"]                                    # a save from before there were elders
    assert len(LifeSim.restore(world, state).creatures()) == len(a.creatures)


def test_experience_rewards_danger():
    assert xp_share(5, 5) == xp_share(5, 1) == xp_share(20, 18) == 1.0
    assert xp_share(20, 16) == pytest.approx(0.5) and xp_share(30, 10) < 0.01
    assert xp_share(12, 8) == 1.0                                # that monster is worth an eighth already
    assert xp_share(20, 23) == pytest.approx(1.3) and xp_share(20, 40) == pytest.approx(1.5)
    assert all(xp_share(lv, f) <= xp_share(lv, f + 1) for lv in range(12, 50) for f in range(11, 55))


def test_a_route_goes_around_land_that_is_too_dangerous(worlds):
    better = 0
    for w in worlds.values():
        wild = w.fields["wild_level"]
        worst = lambda r: max(float(wild[y, x]) for x, y in r.path)      # noqa: E731
        for goal in w.starts[1:6]:
            try:
                short, safe = plan_route(w, w.starts[0], goal), plan_route(w, w.starts[0], goal, level=1)
            except ValueError:
                continue
            assert safe.hours >= short.hours - 1e-6
            exact = plan_route(w, w.starts[0], goal, level=99)
            assert exact.hours == pytest.approx(short.hours)
            dread = lambda r: sum(max(0.0, float(wild[y, x]) - 2.0) for x, y in r.path[1:])      # noqa: E731
            assert dread(safe) <= dread(short)
            better += dread(safe) < dread(short)
    assert better > 0


def test_worlds_of_older_saves_keep_their_land():
    cfg = WorldConfig.preset("pocket", seed=7, danger_zones=False)
    w, new = generate_world(cfg), generate_world(cfg.with_(danger_zones=True))
    raw = generate_world(cfg, until="history")
    assert np.array_equal(w.fields["wild_level"], raw.fields["wild_level"]) and not w.starts and not w.hearts
    assert all(s.kind != "lair" for s in w.sites) and np.array_equal(w.fields["elevation"], new.fields["elevation"])
    f = Frontier(w)
    f.home = (10, 10)
    assert f.level_for((11, 10)) > 0
    from gameui.save import config_of
    old = cfg.to_dict()
    del old["danger_zones"]
    assert config_of({"config": old}) == cfg


def test_real_packs_grow_with_the_tier(world):
    heads = [danger.heads_of(danger.level_of(t)) for t in range(1, 10)]
    assert heads[:2] == [0, 0] and heads[2:] == sorted(heads[2:]) and heads[-1] >= 6
    ogre = next(c for c in A.FAUNA if not c.benign and c.group == (1, 1) and c.level >= 5)
    assert fauna.pack_heads(world.config, ogre, 1, 3.0, 0.9) == 1 and fauna.pack_heads(world.config, ogre, 1, 23.0, 0.0) == 6
    old = WorldConfig.preset("pocket", danger_zones=False)
    assert fauna.pack_heads(old, ogre, 1, 23.0, 0.9) == 1 and fauna.individual_level(old, ogre, 40.0) == ogre.level


def test_every_start_leads_somewhere(worlds):
    for w in worlds.values():
        reach, zones = danger.reachable(w), w.fields["danger"]
        walk = danger._steps_to(w, danger.dry_land(w), zones >= 2, 4)
        assert all(reach[y, x] and zones[y, x] == 1 and walk[y, x] <= 4 for x, y in w.starts)


def test_cleared_rooms_fill_again_but_bosses_stay_dead(world):
    from worldgen.dungeon import Delve
    from worldgen.play.clock import GameClock
    clock = GameClock()
    d = site_dungeon(world, next(s for s in world.sites if s.kind == "lair"))
    delve = Delve(d, rpg.create_party([("Ada", "human", "fighter")], seed=1), clock=clock)
    floor = d.floor(3)
    delve.depth = 3
    delve.here.cleared |= set(floor.packs)
    delve.here.slain_at = {r: clock.minutes for r in floor.packs}
    clock.advance(60 * d.danger - 1)          # an hour for every danger tier
    delve.enter(3)
    assert delve.here.cleared == set(floor.packs)
    saved = delve.to_dict()
    clock.advance(1)
    again = Delve(d, delve.party, clock=clock).load(saved)
    assert "refilled" in [n.kind for n in again.enter(3)]
    entry = floor.room_at(*floor.up)
    assert again.here.cleared == {floor.boss} | ({entry.id} & set(floor.packs) if entry else set())
    for s in saved["floors"].values():                    # a save from before: the hours count from now on
        s.pop("slain_at")
    old = Delve(d, delve.party, clock=clock).load(saved)
    assert "refilled" not in [n.kind for n in old.enter(3)]
