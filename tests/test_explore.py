"""Exploring new cells and portals between cities (worldgen.play.explore, worldgen.play.portals)."""
import json

import numpy as np
import pytest

from worldgen import WorldConfig, generate_world
from worldgen.play import (ExploreRules, Frontier, GameClock, PortalNetwork, PortalRules, ShopError, settlement_tier,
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
    net = PortalNetwork(world)
    p = min(net.portals.values(), key=lambda p: p.id)
    return p.arrival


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


# --------------------------------------------------------------- portals ----
def test_every_city_has_a_portal(world):
    net = PortalNetwork(world)
    cities = [s for s in world.sites if settlement_tier(s) == 3]
    assert len(net) == len(cities) >= 3
    v = world.config.voxels_per_tile
    for p in net.portals.values():
        assert (p.position[0] // v, p.position[1] // v) == p.tile
        assert net.near(*p.arrival) is p and net.in_tile(*p.tile) is p and net.at(world.sites[p.id]) is p
        assert not p.attuned
    assert net.near(0, 0) is None and net.at(-5) is None


def _pair(net):
    """A portal and its nearest link."""
    a = min(net.portals.values(), key=lambda p: p.id)
    b = min(net.links(a), key=lambda q: net.distance(a, q))
    return a, b


def test_links_and_tolls(world, party):
    net = PortalNetwork(world)
    a, b = _pair(net)
    assert net.attune(a) and not net.attune(a) and net.attuned == [a]
    rows = net.destinations(a, party)
    assert rows and rows == sorted(rows, key=lambda r: (r["distance"], r["id"]))
    assert {r["id"] for r in rows} == {q.id for q in net.links(a)}          # nothing attuned yet: only the links
    assert all(not r["attuned"] and r["linked"] for r in rows) and a.id not in {r["id"] for r in rows}
    assert not any(net.hostile(a, q) for q in net.links(a))
    double = net.toll(a, b)
    net.attune(b)
    single = net.toll(a, b)
    r = net.rules
    assert single == int(np.ceil(r.base_toll + r.toll_per_tile * net.distance(a, b)))
    assert single < double <= 2 * single
    assert next(r for r in net.destinations(a, party) if r["id"] == b.id)["attuned"]


def test_travel_pays_takes_time_and_calculates_the_cell(world, party):
    clock = GameClock()
    f = Frontier(world, None, clock)
    net = PortalNetwork(world, clock, f)
    a, b = _pair(net)
    f.start(*a.arrival)
    net.attune(a)
    gold, t0 = total_gold(party), clock.minutes
    cost = net.toll(a, b)
    jump = net.travel(party, a, b.id)
    assert jump.cost == cost and total_gold(party) == gold - cost
    assert clock.minutes == t0 + net.rules.minutes
    assert jump.first and b.attuned and jump.position == b.arrival and net.near(*jump.position) is b
    assert jump.crossing is not None and jump.crossing.via == "portal" and jump.crossing.new
    assert f.here == f.cell_of(*b.arrival) and b.name in jump.crossing.places
    assert len(jump.log) >= 2 and json.dumps(jump.to_dict())
    back = net.travel(party, b, a)                               # home is attuned: the plain toll
    assert not back.first and back.cost < cost and back.crossing is not None and not back.crossing.new
    assert f.here == f.home


def test_travel_can_be_refused(world, party):
    net = PortalNetwork(world, rules=PortalRules(nearest_links=0))
    a, b = _pair(net)
    net.attune(a)
    with pytest.raises(ShopError, match="already there"):
        net.travel(party, a, a)
    for m in party.members:
        m.gold = 0
    with pytest.raises(ShopError, match="toll"):
        net.travel(party, a, b)
    for m in party.members:
        m.gold = 500
    net._links[a.id] = []                                        # a portal nobody told the party about
    with pytest.raises(ShopError, match="on foot"):
        net.travel(party, a, b)
    assert total_gold(party) == 1500 and not b.attuned
    net.attune(b)                                                # found on foot: now it answers
    assert net.travel(party, a, b).destination is b
    with pytest.raises(ShopError, match="no portal"):
        net.travel(party, 10 ** 6, b)


def test_hostile_realms_close_their_links(world):
    net = PortalNetwork(world)
    for a in net.portals.values():
        for b in net.portals.values():
            if a.civ_id != b.civ_id and a.civ_id is not None and b.civ_id is not None:
                world_rel = world.civilizations[a.civ_id].relations
                saved = dict(world_rel)
                try:
                    world_rel[b.civ_id] = -200
                    fresh = PortalNetwork(world)
                    assert fresh.hostile(a.id, b.id) and b.id not in {q.id for q in fresh.links(a.id)}
                    fresh.attune(b.id)                           # a portal the party found itself always answers
                    assert b.id in {r["id"] for r in fresh.destinations(a.id)}
                finally:
                    world_rel.clear()
                    world_rel.update(saved)
                return
    pytest.skip("this world has only one realm with cities")


def test_portals_survive_saving(world):
    clock = GameClock()
    net = PortalNetwork(world, clock)
    a, b = _pair(net)
    net.attune(a)
    clock.advance(90)
    net.attune(b)
    other = PortalNetwork(world)
    other.load(json.loads(json.dumps(net.to_dict())))
    assert [p.id for p in other.attuned] == [a.id, b.id] and other.at(b.id).attuned_at == b.attuned_at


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
    p = min(PortalNetwork(world).portals.values(), key=lambda p: p.id)
    cx, cy = f.cell_of(*p.arrival)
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
