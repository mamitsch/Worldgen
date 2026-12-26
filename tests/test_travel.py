"""Journeys over the world map (worldgen.play.travel)."""
import numpy as np
import pytest

from worldgen import WorldConfig, generate_world
from worldgen.play import (Frontier, GameClock, Journey, Route, RestRules, TravelError, TravelRules, plan_route,
                           settlement_tier)
from worldgen.rpg import create_party
from worldgen.sim import LifeSim

PEACE = TravelRules(meet_base=0, meet_per_level=0)
CALM = RestRules(ambush_base=0, ambush_per_level=0, ambush_near=0)


@pytest.fixture(scope="module")
def world():
    return generate_world(WorldConfig.preset("smaller", seed=7))


@pytest.fixture
def party():
    return create_party([("Brenna", "dwarf", "fighter"), ("Sil", "elf", "mage"), ("Ol", "human", "priest")], seed=7)


def _dry(world):
    return ~world.fields["ocean"] & (world.fields["water"] != 2)


def _landmasses(world):
    """Label of every dry tile's landmass by the walking rules, found independently of ``plan_route``."""
    dry, (H, W) = _dry(world), world.shape
    label = np.full((H, W), -1)
    n = 0
    for sy, sx in np.argwhere(dry):
        if label[sy, sx] >= 0:
            continue
        stack = [(sx, sy)]
        label[sy, sx] = n
        while stack:
            x, y = stack.pop()
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):      # a diagonal needs land beside it: same component
                nx, ny = (x + dx) % W, y + dy
                if 0 <= ny < H and dry[ny, nx] and label[ny, nx] < 0:
                    label[ny, nx] = n
                    stack.append((nx, ny))
        n += 1
    return label


@pytest.fixture(scope="module")
def ends(world):
    """(start, far goal on the same landmass, goal on another one)."""
    label = _landmasses(world)
    home = min((s for s in world.sites if settlement_tier(s) == 3), key=lambda s: s.id)
    mine = np.argwhere(label == label[home.y, home.x])
    far = max(mine.tolist(), key=lambda t: abs(t[0] - home.y) + abs(t[1] - home.x))
    other = np.argwhere((label >= 0) & (label != label[home.y, home.x]))[0]
    return (home.x, home.y), (far[1], far[0]), (int(other[1]), int(other[0]))


def test_routes_stay_on_land(world, ends):
    start, far, _ = ends
    r = plan_route(world, start, far)
    dry, W = _dry(world), world.config.width
    assert r.path[0] == start and r.path[-1] == far and len(r.legs) == len(r.path) - 1 >= 3
    for (ax, ay), (bx, by) in zip(r.path, r.path[1:]):
        dx = (bx - ax + W // 2) % W - W // 2
        assert dry[by, bx] and max(abs(dx), abs(by - ay)) == 1
        if dx and by != ay:
            assert dry[ay, bx] or dry[by, ax]                       # never through the gap between two seas
    assert r.hours >= 6 * (len(r.path) - 1) and "hours on foot" in r.text
    assert plan_route(world, start, start).hours == 0


def test_the_sea_cannot_be_walked(world, ends):
    start, _, other = ends
    with pytest.raises(TravelError, match="array stone"):
        plan_route(world, start, other)
    y, x = np.argwhere(world.fields["ocean"])[0]
    with pytest.raises(TravelError, match="ship"):
        plan_route(world, start, (x, y))


def test_a_peaceful_journey_takes_days_and_nights(world, party, ends):
    start, far, _ = ends
    clock = GameClock()
    route = plan_route(world, start, far, PEACE)
    j = Journey(world, party, clock, route, rest_rules=CALM)
    stop = j.go()
    assert stop.kind == "arrived" and stop.tile == far and j.over and j.fights == 0
    assert j.camps >= 1 and abs(j.camps - route.nights) <= 1
    hours = (clock.minutes - 8 * 60) / 60
    assert route.hours + 6 * j.camps <= hours <= route.hours + 12 * j.camps + 1
    assert "arrives after" in stop.log[-1]
    with pytest.raises(TravelError):
        j.go()


def test_no_night_march(world, party):
    clock = GameClock(23 * 60)
    j = Journey(world, party, clock, Route([(5, 5), (6, 5)], [6.0], PEACE), rest_rules=CALM)
    j.go()
    assert j.camps == 1 and (clock.day, clock.hour) == (2, 13)       # slept until 7, then six hours on foot


def test_the_road_is_dangerous(world, party, ends):
    """Encounters happen, stop the journey, and it goes on afterwards; at most one raid a night."""
    start, far, _ = ends
    route = plan_route(world, start, far)
    met = nights = raids = 0
    for k in range(12):
        clock = GameClock(8 * 60 + k)
        f = Frontier(world, None, clock)
        f.home = (0, 0)
        j = Journey(world, party, clock, route, f)
        last = None
        while (stop := j.go()).kind == "encounter":
            assert stop.creatures and all(c.species and c.level >= 1 for c in stop.creatures)
            assert stop.tile in route.path and stop.log and not j.over
            if stop.at_night:
                raids += 1
                assert last is None or clock.minutes - last > 6 * 60
                last = clock.minutes
            else:
                met += 1
            for m in party.members:
                m.conditions.clear()
        nights += j.camps
        assert stop.kind == "arrived" and len(f.records) == 0        # nothing on the way was calculated
        assert j.fights <= 40
    assert met >= 3 and 1 <= raids <= nights


def test_the_same_journey_meets_the_same_monsters(world, party, ends):
    route = plan_route(world, ends[0], ends[1])

    def run():
        j, out = Journey(world, party, GameClock(), route), []
        for m in party.members:
            m.conditions.clear()
        while (s := j.go()).kind == "encounter":
            out.append((s.tile, s.at_night, [c.species for c in s.creatures]))
        return out
    assert run() == run()


def test_danger_follows_the_land(world, party, ends):
    start, far, _ = ends
    f = Frontier(world, None, GameClock())
    v = world.config.voxels_per_tile
    f.home = f.cell_of(start[0] * v + v // 2, start[1] * v + v // 2)
    j = Journey(world, party, f.clock, plan_route(world, start, far), f)
    assert j.danger(start) == 1 and j.danger(far) == pytest.approx(float(world.fields["wild_level"][far[1], far[0]]))
    assert j.chance(start) < j.chance(far) <= j.rules.meet_max


def test_breaking_off_and_the_cells_left_behind(world, party, ends):
    start, far, _ = ends
    clock, sim = GameClock(), LifeSim(world)
    clock.subscribe(lambda c, m: sim.advance(min(m, 15), night=c.is_night))
    f = Frontier(world, sim, clock)
    v = world.config.voxels_per_tile
    x, y = start[0] * v + v // 2, start[1] * v + v // 2
    f.start(x, y)
    before = sorted((c.uid, c.x, c.y) for c in sim.creatures())
    j = Journey(world, party, clock, plan_route(world, start, far), f)
    assert not f.awake and not sim.cells
    j.go()
    stop = j.stop()
    assert stop.kind == "stopped" and j.over and stop.tile in j.route.path
    f.move(x, y, via="travel")                                       # wherever the party ends up, home is unchanged
    assert sorted((c.uid, c.x, c.y) for c in sim.creatures()) == before
