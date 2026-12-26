"""Exploring new cells and travelling between waystones (worldgen.play.explore, worldgen.play.waystones)."""
import json

import numpy as np
import pytest

from worldgen import WorldConfig, generate_world
from worldgen.play import (ExploreRules, Frontier, GameClock, ShopError, Waystones, settlement_tier,
                           total_gold)
from worldgen.rpg import create_party
from worldgen.sim import LifeSim


@pytest.fixture(scope="module")
def world():
    return generate_world(WorldConfig.preset("smaller", seed=7))


@pytest.fixture
def party():
    p = create_party([("Brenna", "dwarf", "fighter"), ("Sil", "elf", "mage"), ("Ol", "human", "priest")], seed=7)
    for m in p.members:
        m.gold = 100
    return p


def _home(world):
    """A voxel column on land, in the middle of a cell, away from the edges of the world."""
    return _cities(world)[0].position


def _cities(world):
    """The waystones of the cities."""
    net = Waystones(world)
    return [net.of(s) for s in world.sites if settlement_tier(s) == 3]


@pytest.fixture(scope="module")
def walked(world):
    """A game that started in a city and walked two cells east, with two cells kept awake."""
    clock, sim = GameClock(), LifeSim(world)
    clock.subscribe(lambda c, m: sim.advance(m, night=c.is_night, max_ticks=15))
    f = Frontier(world, sim, clock, ExploreRules(active_cells=2))
    x, y = _home(world)
    start = f.start(x, y)
    return {"f": f, "sim": sim, "clock": clock, "x": x, "y": y, "start": start, "crossings": []}


# ----------------------------------------------------------------- cells ----
def test_cells_form_a_grid_around_the_planet(world):
    f, cfg = Frontier(world), world.config
    assert f.side == cfg.embark_size * cfg.chunk_size
    assert f.cells_x * f.side == cfg.world_voxels_x
    assert f.cell_of(0, 0) == (0, 0) and f.cell_of(f.side, f.side - 1) == (1, 0)
    assert f.cell_of(-1, 0) == (f.cells_x - 1, 0) and f.cell_of(cfg.world_voxels_x, 0) == (0, 0)
    assert f.distance((0, 5), (f.cells_x - 1, 5)) == 1
    assert (f.cells_x - 1, 5) in f.neighbours((0, 5)) and len(f.neighbours((3, 5))) == 8
    assert len(f.neighbours((3, 0))) == 5
    assert f.blocked(10, -1) and f.blocked(10, f.cells_y * f.side) and not f.blocked(10, 10)
    with pytest.raises(ValueError):
        f.move(10, -1)
    assert f.here is None


def test_every_cell_but_the_home_is_as_dangerous_as_its_zone(world):
    f = Frontier(world)
    f.home = f.cell_of(*_home(world))
    assert f.level_for(f.home) == world.config.start_level
    assert all(f.level_for(c) == 0 for c in f.neighbours(f.home))


def test_without_zones_levels_climb_from_home_to_the_wild():
    world = generate_world(WorldConfig.preset("smaller", seed=7, danger_zones=False))
    f = Frontier(world)
    x, y = _home(world)
    f.home = f.cell_of(x, y)
    assert f.level_for(f.home) == world.config.start_level
    east = [((f.home[0] + k) % f.cells_x, f.home[1]) for k in range(1, 12)]
    levels = [f.level_for(c) for c in east]
    tame = [lv for lv in levels if lv]
    assert tame and tame == sorted(tame) and tame[0] == world.config.start_level + f.rules.level_step
    for c, lv in zip(east, levels):
        assert lv == 0 or lv < f.wild_level(c)                  # never harder than the land itself
    assert levels[-1] == 0                                       # far from home the land is simply wild
    rec = f.record(east[0])
    f.home = east[5]                                             # whatever happens later ...
    assert f.record(east[0]) is rec and f.level_of(east[0]) == levels[0]   # ... a calculated cell keeps its level


def test_start_and_crossing(walked):
    f, x, y = walked["f"], walked["x"], walked["y"]
    start = walked["start"]
    assert start.new and start.calculated and start.via == "start" and start.record.level == f.cfg.start_level
    assert f.home == f.here == f.cell_of(x, y) and f.is_awake(f.home)
    assert f.move(x + 1, y) is None or f.cell_of(x + 1, y) != f.home
    x1 = f.rect(f.home)[2]                                       # first column of the eastern neighbour
    c = f.move(x1, y)
    walked["crossings"].append(c)
    assert c is not None and c.new and c.calculated and c.direction == "east" and c.origin == f.home
    assert c.cell == f.here == ((f.home[0] + 1) % f.cells_x, f.home[1])
    assert "unexplored" in c.text and f.is_awake(c.cell)
    assert f.move(x1 + 5, y) is None                             # still the same cell
    back = f.move(x1 - 1, y)
    assert back is not None and not back.new and not back.calculated and back.direction == "west" and back.text == ""
    assert back.record.visits == 2
    assert [r.cell for r in f.explored] == [f.home, c.cell] and f.summary()["explored"] == 2
    assert json.dumps(c.to_dict())


def test_a_new_cell_joins_its_neighbour_without_a_seam(world, walked):
    f = walked["f"]
    home, east = f.home, ((f.home[0] + 1) % f.cells_x, f.home[1])
    a, b = f.area(home), f.area(east)
    assert a.level == f.level_of(home) and b.level == f.level_of(east) and a.level != b.level
    e = world.config.embark_size
    both = world.area(a.rx, a.ry, 2 * e, e, level=0)             # one window over both cells
    n = f.side
    assert np.array_equal(both.materials[:n], a.materials) and np.array_equal(both.materials[n:], b.materials)
    assert np.array_equal(both.surface[:n], a.surface) and np.array_equal(both.surface[n:], b.surface)
    step = np.abs(a.surface[-1, :].astype(int) - b.surface[0, :].astype(int))
    inner = np.abs(np.diff(a.surface.astype(int), axis=0))
    assert step.max() <= max(2, inner.max())                     # the border is no steeper than the land inside
    # the monster level is continuous too: both cells show the wild level at their shared edge
    assert np.allclose(a.level_map[-1, :], b.level_map[0, :], atol=0.35)
    assert abs(float(a.level_map[n // 2, n // 2]) - a.level) < 0.05
    # buildings that reach over the border are the same objects on both sides
    shared = {s for s in a.structures if s.x + s.w > a.origin[0] + n} & set(b.structures)
    over = [s for s in a.structures if s.x < a.origin[0] + n < s.x + s.w]
    assert all(s in shared for s in over)
    for c in a.creatures:
        assert a.origin[0] <= c.x < a.origin[0] + n and a.origin[1] <= c.y < a.origin[1] + n


def test_the_land_left_behind_stays_as_it_was(walked):
    f, sim, clock, x, y = walked["f"], walked["sim"], walked["clock"], walked["x"], walked["y"]
    home = f.home
    key = (*f.region(home), f.cfg.embark_size, f.cfg.embark_size)
    sim.set_actors([(x, y, 0)])
    clock.advance(30)                                            # the home cell lives for a while

    def snapshot():
        return sorted((c.uid, c.x, c.y, c.z) for c in sim.creatures(cell=key))

    before = snapshot()
    assert before
    x1 = f.rect(home)[2]
    f.move(x1, y)
    c = f.move(x1 + f.side, y)                                   # two cells east: with two awake, home falls asleep
    assert c.new and c.record.ring == 2
    assert not f.is_awake(home) and key in sim.dormant and len(f.awake) == 2
    sim.set_actors([(x1 + f.side, y, 0)])
    clock.advance(120)                                           # two hours pass elsewhere
    assert len(f.records) == 3
    back = f.move(x, y, via="travel")
    assert not back.new and not back.calculated and f.is_awake(home) and key in sim.cells
    assert snapshot() == before                                  # it wakes exactly as it fell asleep
    assert f.records[home].level == f.cfg.start_level and f.records[home].visits >= 2


def test_frontier_survives_saving(world, walked):
    f, sim = walked["f"], walked["sim"]
    data = json.loads(json.dumps(f.to_dict()))
    sim2 = LifeSim.restore(world, json.loads(json.dumps(sim.state())))
    g = Frontier(world, sim2, GameClock(), f.rules)
    g.load(data)
    assert g.home == f.home and g.here == f.here and sorted(g.awake) == sorted(f.awake)
    assert {c: (r.level, r.entered, r.visits) for c, r in g.records.items()} == \
           {c: (r.level, r.entered, r.visits) for c, r in f.records.items()}
    assert len(sim2.creatures()) == len(sim.creatures())
    assert g.move(*f.centre(f.here)) is None


def test_frontier_without_a_simulation(world):
    f = Frontier(world, rules=ExploreRules(wake_neighbours=True))
    x, y = _home(world)
    f.start(x, y)
    assert len(f.records) == 9 and len(f.explored) == 1          # the ring around home is calculated, not explored
    assert all(r.via == "sight" for r in f.calculated if r.cell != f.home)
    assert [r.cell for r in f.known] == [f.home]
    assert 1 <= f.danger_at(x, y) <= 20


# ------------------------------------------------------------- waystones ----
def test_every_settlement_has_a_stone_in_the_open(world):
    from worldgen.dungeon.gen import entrance_site_at
    net = Waystones(world)
    v = world.config.voxels_per_tile
    homes = [s for s in world.sites if settlement_tier(s) > 0]
    assert len(homes) > 10
    for s in homes:
        p = net.of(s)
        assert p is not None and not p.wild and p.tile == (s.x, s.y)
        assert (p.position[0] // v, p.position[1] // v) == p.tile
        assert net.near(*p.position) is p and net.by_id(p.id) is p
        assert net.near(p.position[0] + net.rules.reach + 1, p.position[1]) is None
        assert all(st.kind == "yard" for st in world.structures_in(p.position[0], p.position[1], p.position[0] + 1, p.position[1] + 1, level=0))
        assert entrance_site_at(world, *p.position, 2) is None                 # one key press, one meaning
    assert not net.touched
    assert all(net.in_tile(*t) is not None for t in world.starts)


def test_a_few_stones_stand_in_the_wild(world):
    net = Waystones(world)
    H, W = world.shape
    homes = {(s.x, s.y) for s in world.sites if settlement_tier(s) > 0}
    deep = {(x, y) for x, y, tier in world.hearts if tier >= net.rules.dungeon_danger}
    wild = [(x, y) for y in range(H) for x in range(W) if net.has_stone(x, y) and (x, y) not in homes | deep]
    land = int((~world.fields["ocean"].astype(bool)).sum())
    assert 1 <= len(wild) <= 0.12 * land and not any(world.fields["ocean"][y, x] for x, y in wild)
    again = Waystones(world)
    for t in wild:
        p = net.in_tile(*t)
        if p is None:
            continue
        assert p.wild and p == again.in_tile(*t) and net.by_id(p.id) is p      # the seed decides, nothing else
        stone, steps, dx, dy = net.sense(p.position[0] - 20, p.position[1])
        assert stone is p and (steps, dx, dy) == (20, 20, 0)
        assert net.touch(p) and not net.touch(p) and net.sense(p.position[0] - 20, p.position[1]) is None


@pytest.mark.parametrize("size, seed", [("pocket", 3), ("smaller", 7)])
def test_dungeons_of_high_danger_have_a_stone_at_their_entrance(size, seed):
    from worldgen.dungeon.gen import dungeon_sites, entrance_of, entrance_site_at
    w = generate_world(WorldConfig.preset(size, seed=seed))
    net = Waystones(w)
    sites = {(s.x, s.y): s for s in dungeon_sites(w)}
    high = [(x, y, tier) for x, y, tier in w.hearts if tier >= 4]
    assert high
    for x, y, tier in high:
        p = net.in_tile(x, y)
        assert p is not None and p.danger == tier and p.wild and net.by_id(p.id) is p and not net.touched
        gap = max(abs(a - b) for a, b in zip(p.position, entrance_of(w, sites[x, y])))
        assert 6 < gap <= 40                                                   # in sight, but one key press has one meaning
        assert entrance_site_at(w, *p.position, 4) is None


def _village(world, net):
    return next(net.of(s) for s in world.sites if settlement_tier(s) == 1)


def test_only_touched_stones_answer_a_village(world, party):
    net = Waystones(world)
    a, b = _village(world, net), _cities(world)[0]
    net.touch(a)
    assert net.destinations(a, party) == [] and net.told(a) == []
    with pytest.raises(ShopError, match="touch it first"):
        net.travel(party, a, b.id)
    net.touch(b)
    (row,) = net.destinations(a, party)
    assert row["id"] == b.id and row["known"]
    r = net.rules
    assert row["toll"] == net.toll(a, b) == int(np.ceil(r.base_toll + r.toll_per_tile * net.distance(a, b)))
    with pytest.raises(ShopError, match="already there"):
        net.travel(party, a, a.id)
    for m in party.members:
        m.gold = 0
    assert not net.destinations(a, party)[0]["affordable"]
    with pytest.raises(ShopError, match="toll"):
        net.travel(party, a, b.id)


def test_a_city_tells_of_a_few_others_at_twice_the_toll(world, party):
    clock = GameClock()
    f = Frontier(world, None, clock)
    net = Waystones(world, clock, f)
    a = next(c for c in _cities(world) if net.told(c))
    f.start(*a.position)
    net.touch(a)
    rows = net.destinations(a, party)
    assert rows and not any(r["known"] for r in rows) and all(net.by_id(r["id"]).site is not None for r in rows)
    b = net.by_id(rows[0]["id"])
    double, gold, t0 = net.toll(a, b), total_gold(party), clock.minutes
    leap = net.travel(party, a, b.id)
    assert leap.cost == double and total_gold(party) == gold - double and clock.minutes == t0 + net.rules.minutes
    assert leap.first and b.id in net.touched and leap.position == b.position
    assert leap.crossing is not None and leap.crossing.via == "stone" and f.here == f.cell_of(*b.position)
    assert net.toll(a, b) < double <= 2 * net.toll(a, b)                       # from now on the plain toll
    back = net.travel(party, b, a.id)
    assert not back.first and f.here == f.home


def test_every_land_with_a_city_can_be_reached():
    from worldgen.stages.danger import dry_land, landmass
    w = generate_world(WorldConfig.preset("smaller", seed=3))              # two continents that do not trade
    net = Waystones(w)
    dry = dry_land(w)
    start = w.starts[0]
    reached = landmass(w, dry, [start], np.zeros_like(dry))
    assert not all(reached[p.tile[1], p.tile[0]] for p in _cities(w))
    for _ in range(4):
        for p in _cities(w):
            if reached[p.tile[1], p.tile[0]]:
                landmass(w, dry, [q.tile for q in net.told(p)], reached)
    assert all(reached[p.tile[1], p.tile[0]] for p in _cities(w))


def test_hostile_realms_tell_nothing(world):
    cities = _cities(world)
    pair = next(((a, b) for a in cities for b in Waystones(world).told(a)
                 if None not in (world.sites[a.site].civ_id, world.sites[b.site].civ_id)
                 and world.sites[a.site].civ_id != world.sites[b.site].civ_id), None)
    if pair is None:
        pytest.skip("no city of this world is told of one in another realm")
    a, b = pair
    relations = world.civilizations[world.sites[a.site].civ_id].relations
    saved = dict(relations)
    try:
        relations[world.sites[b.site].civ_id] = -200
        fresh = Waystones(world)
        if b.site not in fresh._crossings.get(a.site, []):
            assert b.id not in {s.id for s in fresh.told(a)}
        fresh.touch(b)                                           # a stone the party found itself always answers
        assert b.id in {r["id"] for r in fresh.destinations(a)}
    finally:
        relations.clear()
        relations.update(saved)


def test_touched_stones_survive_saving(world):
    clock = GameClock()
    net = Waystones(world, clock)
    a, b = _cities(world)[0], _village(world, net)
    net.touch(a)
    clock.advance(90)
    net.touch(b)
    other = Waystones(world)
    other.load(json.loads(json.dumps(net.to_dict())))
    assert other.touched == net.touched and [s.id for s in other.known] == [a.id, b.id]


# ---------------------------------------------------------- the safe start ----
def _start_town(world):
    """(site, column next to its inn) of a place with an inn building."""
    from worldgen.layout import service_buildings
    towns = [s for s in world.sites if settlement_tier(s) >= 2 and "inn" in service_buildings(world, s.id)]
    s = min(towns, key=lambda s: s.id)
    inn = service_buildings(world, s.id)["inn"]
    return s, (inn.x + inn.w // 2, inn.y + inn.h + 2)


@pytest.mark.parametrize("seed", [2, 5, 7, 13, 19, 20, 23])
def test_the_start_and_every_shop_door_have_the_start_level(seed):
    from worldgen.stages import fauna
    from worldgen.layout import service_buildings
    w = generate_world(WorldConfig.preset("smaller", seed=seed))
    site, (x, y) = _start_town(w)
    f = Frontier(w)
    f.home = f.cell_of(x, y)
    f.haven = f._make_haven(x, y)
    assert f.danger_at(x, y) == w.config.start_level
    for st in service_buildings(w, site.id).values():
        for gx, gy in ((st.x, st.y), (st.x + st.w, st.y), (st.x, st.y + st.h), (st.x + st.w, st.y + st.h)):
            assert f.danger_at(gx, gy) == w.config.start_level
    assert len({c.group for c in f.area(f.home).creatures if fauna.is_starter(c)}) >= 8      # enough to fight nearby
    h = f.haven                                                    # beyond its rim the land is what it was
    far = (h.x + int(h.radius + h.fade) + 2, h.y)
    with_haven = f.danger_at(*far)
    f.haven = None
    assert with_haven == f.danger_at(*far)


def test_a_haven_reaches_over_the_border_without_a_seam(world):
    from worldgen.stages.fauna import EDGE_STRIP, Haven
    e, side = world.config.embark_size, world.config.embark_size * world.config.chunk_size
    f = Frontier(world)
    cx, cy = f.cell_of(*_home(world))
    border = (cx + 1) * side
    haven = Haven(border - 10, cy * side + side // 2, 40, 64)       # ten columns from the eastern border
    a = world.area(cx * e, cy * e, level=1, haven=haven)
    b = world.area((cx + 1) * e, cy * e, level=2.5, haven=haven)
    plain = world.area(cx * e, cy * e, level=1)
    mid = side // 2
    assert a.level_map[-1, mid] == b.level_map[0, mid] == 1 and plain.level_map[-1, mid] > 1.5
    assert np.allclose(a.level_map[-1], b.level_map[0], atol=0.35)
    assert (a.level_map <= plain.level_map + 1e-5).all()
    assert np.array_equal(a.materials, plain.materials)              # only the creatures know about it
    # a pack that stands across the border is one pack, of one species, seen from both sides
    first = {c.group: c.species for c in a.creatures if c.x >= border - EDGE_STRIP}
    second = {c.group: c.species for c in b.creatures if c.x < border + EDGE_STRIP}
    assert all(first[g] == second[g] for g in set(first) & set(second))


def test_the_haven_is_saved(world):
    f = Frontier(world, LifeSim(world), GameClock())
    _, (x, y) = _start_town(world)
    f.start(x, y)
    g = Frontier(world, LifeSim.restore(world, json.loads(json.dumps(f.sim.state()))), GameClock())
    g.load(json.loads(json.dumps(f.to_dict())))
    assert g.haven == f.haven is not None and g.danger_at(x, y) == 1
    assert all(c.haven == f.haven for c in g.sim.cells.values())
    slept = LifeSim.restore(world, json.loads(json.dumps(f.sim.state())), awake=())
    key = next(iter(slept.dormant))
    slept.activate(*key)                                            # a cell that slept in the save game
    assert slept.cells[key].haven == f.haven
    f.depart()                                                      # a long journey: everything sleeps
    assert not f.awake and not f.sim.cells and f.here is None
    f.sim.advance(5)
    back = f.move(x, y, via="travel")
    assert back is not None and not back.new and f.is_awake(f.home)


def test_looking_around_after_loading_makes_no_cell_known(world):
    f = Frontier(world, clock=GameClock())
    x, y = _home(world)
    f.start(x, y)
    f.move(f.rect(f.home)[2], y)
    g = Frontier(world, clock=GameClock())
    data = json.loads(json.dumps(f.to_dict()))
    g.load(dict(data, awake=[data["here"]]))                        # as gameui.save does
    known = {r.cell for r in f.known}
    for c in g.neighbours(g.here):                                  # what drawing the map does
        g.wake(c)
    assert {r.cell for r in g.known} == known and len(g.calculated) > len(known)


def test_arriving_by_road_counts_as_a_visit(world):
    from worldgen.play import ServiceBook
    book = ServiceBook(world)
    a, b = [s for s in world.sites if settlement_tier(s) == 3][:2]
    book.visit(a)
    assert book.arrive(b.x, b.y).settlement == b.id and book.refuge().id == b.id
    settled = {(s.x, s.y) for s in world.sites if settlement_tier(s)}
    empty = next((x, y) for y in range(world.config.height) for x in range(world.config.width) if (x, y) not in settled)
    assert book.arrive(*empty) is None and book.refuge().id == b.id


def test_the_land_left_behind_by_a_waystone_falls_asleep(world):
    """Else the simulation spans all the land between two stones, and every step takes a tenth of a second."""
    sim = LifeSim(world)
    f = Frontier(world, sim)
    a, b = [s for s in world.sites if s.kind in ("city", "capital", "town")][:2]
    v = world.config.voxels_per_tile
    f.start(a.x * v + v // 2, a.y * v + v // 2)
    old = list(f.awake)
    f.move(b.x * v + v // 2, b.y * v + v // 2, via="stone")
    assert f.distance(old[0], f.here) > f.rules.sleep_beyond
    assert all(f.distance(c, f.here) <= f.rules.sleep_beyond for c in f.awake) and not set(old) & set(f.awake)
    assert max(sim._size) <= 5 * world.config.embark_size * world.config.chunk_size
