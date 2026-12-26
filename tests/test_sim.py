"""Life simulation: roaming, the automaton, cell borders, determinism, save and load.

Run with:  python -m pytest tests/test_sim.py
"""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from worldgen import WorldConfig, generate_world          # noqa: E402
from worldgen.data import behavior as B                   # noqa: E402
from worldgen.data import fauna as A                      # noqa: E402
from worldgen.sim import LifeSim, SimConfig               # noqa: E402
from worldgen.sim.__main__ import start_tile              # noqa: E402
from worldgen.sim.life import LAND                        # noqa: E402

_cache = {}
E_ = 4                                                    # cell size in region tiles


def world():
    if "w" not in _cache:
        _cache["w"] = generate_world(WorldConfig.preset(33, seed=7))
    return _cache["w"]


def start_cell():
    """Region-tile corner of the start cell, on the grid of cells."""
    if "cell" not in _cache:
        a = world().area_of_tile(*start_tile(world()), E_)
        _cache["cell"] = (a.rx // E_ * E_, a.ry // E_ * E_)
    return _cache["cell"]


def area(dx=0, level=1):
    key = ("area", dx, level)
    if key not in _cache:
        rx, ry = start_cell()
        _cache[key] = world().area(rx + dx * E_, ry, E_, E_, level)
    return _cache[key]


def new_sim(cells=(0,), **cfg):
    sim = LifeSim(world(), SimConfig(**cfg))
    keys = [sim.activate(0, 0, area=area(dx)) for dx in cells]
    return sim, keys


def dist_home(c, wv):
    dx = (c.x - c.home[0] + wv // 2) % wv - wv // 2
    return float(np.hypot(dx, c.y - c.home[1]))


def test_every_species_has_a_behaviour():
    for c in A.FAUNA:
        b = B.behavior_of(c.key)
        assert b.roam >= 0 and 0 < b.pace <= 1 and b.senses > 0
    assert B.behavior_of("deer").diet == B.GRAZER and B.behavior_of("wolf").diet == B.HUNTER
    assert B.behavior_of("golem").roam < B.behavior_of("deer").roam < B.behavior_of("dragon").roam


def test_start_state_is_the_generated_one():
    sim, (key,) = new_sim()
    made = sorted((c.species, c.x, c.y, c.z, c.layer, c.group) for c in area().creatures)
    live = sorted((c.species, c.x, c.y, c.z, c.layer, c.group) for c in sim.creatures())
    assert made == live
    assert len({c.uid for c in sim.creatures()}) == len(made)


def test_creatures_move_and_stay_in_their_range():
    sim, _ = new_sim()
    wv = world().config.world_voxels_x
    before = {c.uid: (c.x, c.y) for c in sim.creatures()}
    sim.step(300)
    after = {c.uid: c for c in sim.creatures()}
    moved = sum(1 for u, p in before.items() if u in after and (after[u].x, after[u].y) != p)
    assert moved > 0.6 * len(before)
    for c in after.values():
        assert dist_home(c, wv) <= c.roam + 1.5, (c.species, dist_home(c, wv), c.roam)


def test_the_generated_area_is_untouched():
    a = area()
    before = [(c.species, c.x, c.y, c.z) for c in a.creatures]
    sim = LifeSim(world())
    sim.activate(0, 0, area=a)
    sim.step(50)
    assert before == [(c.species, c.x, c.y, c.z) for c in a.creatures]


def test_creatures_stand_on_valid_ground_one_per_column():
    sim, _ = new_sim()
    a = area()
    sim.step(200)
    seen = set()
    for c in sim.creatures():
        lx, ly = c.x - a.origin[0], c.y - a.origin[1]
        assert 0 <= lx < a.surface.shape[0] and 0 <= ly < a.surface.shape[1]      # the only active cell is a pen
        medium = A.BY_KEY[c.species].medium
        if c.layer == 0 and medium == A.LAND:
            assert c.z == a.surface[lx, ly] + 1 and sim._stand[LAND, lx, ly] >= 0
        dom = (c.layer, medium if c.layer == 0 else "cave")
        assert (dom, c.x, c.y) not in seen
        seen.add((dom, c.x, c.y))


def test_roam_is_configurable():
    wv = world().config.world_voxels_x

    def spread(**cfg):
        sim, _ = new_sim(predation=False, breeding=False, **cfg)
        sim.step(250)
        ds = [dist_home(c, wv) for c in sim.creatures() if not A.BY_KEY[c.species].benign]
        return float(np.mean(ds)), max(ds)
    still, normal, wide = spread(monster_roam_scale=0.0), spread(), spread(monster_roam_scale=3.0)
    assert still[1] <= 1.5 < normal[0] < wide[0]
    sim, _ = new_sim(overrides={"monster": 2, "deer": B.Behavior(5, 1.0, B.GRAZER)})
    assert sim.behavior("ogre").roam == 2 and sim.behavior("deer").roam == 5
    sim.configure(SimConfig(roam_scale=2.0))
    assert sim.behavior("deer").roam == 2 * B.behavior_of("deer").roam


def test_same_calls_same_world():
    def run():
        sim, _ = new_sim()
        sim.set_actors([(area().origin[0] + 96, area().origin[1] + 96, 0)])
        ev = sim.step(120)
        return [(c.uid, c.x, c.y, c.z, c.mood) for c in sim.creatures()], ev
    assert run() == run()


def test_forage_is_grazed_and_grows_back():
    sim, _ = new_sim()
    sim.step(150)
    forage, cap = sim.field("forage"), sim.field("capacity")
    assert (forage <= cap + 1e-9).all() and (forage >= 0).all()
    assert forage.sum() < cap.sum() * 0.999                     # somebody ate
    assert sim.field("prey").max() > 0 and (sim.field("prey") >= 0).all()
    empty = LifeSim(world(), SimConfig())
    empty.activate(0, 0, area=area())
    empty._a = {k: v[:0] for k, v in empty._a.items()}
    empty._f["forage"] *= 0.2
    empty.step(400)
    assert empty.field("forage").sum() > 0.95 * empty.field("capacity").sum()


def test_hunters_kill_and_packs_refill():
    sim, _ = new_sim()
    n0 = len(sim)
    ev = sim.step(1500)
    kills = [e for e in ev if e["type"] == "kill"]
    births = [e for e in ev if e["type"] == "birth"]
    assert kills and births
    for e in kills:
        assert A.BY_KEY[e["prey"]].level <= A.BY_KEY[e["hunter"]].level
    assert len(sim) == n0 - len(kills) + len(births)
    assert len(sim) <= n0                                       # births only refill what was lost
    quiet, _ = new_sim(predation=False, breeding=False)
    assert quiet.step(300) == [] and len(quiet) == n0


def test_inactive_border_is_a_wall_active_border_is_open():
    wv = world().config.world_voxels_x
    a, b = area(0), area(1)
    edge = a.origin[0] + a.surface.shape[0]                     # first column of the eastern neighbour
    alone, _ = new_sim(roam_scale=20.0, pace_scale=2.0, predation=False, breeding=False)
    alone.step(400)
    assert all((c.x - a.origin[0]) % wv < a.surface.shape[0] for c in alone.creatures())
    both, (ka, kb) = new_sim((0, 1), roam_scale=20.0, pace_scale=2.0, predation=False, breeding=False)
    first = {c.uid: (c.x - a.origin[0]) % wv < a.surface.shape[0] for c in both.creatures()}
    assert sum(first.values()) == len(a.creatures) and len(first) == len(a.creatures) + len(b.creatures)
    both.step(400)
    now = {c.uid: (c.x - a.origin[0]) % wv < a.surface.shape[0] for c in both.creatures()}
    crossed = sum(1 for u in now if now[u] != first[u])
    assert crossed > 0
    assert len(both.creatures(ka)) + len(both.creatures(kb)) == len(both)
    assert edge == b.origin[0] or (edge % wv) == b.origin[0] % wv


def test_packs_cut_by_a_border_are_one_pack():
    both, _ = new_sim((0, 1))
    ga, gb = {c.group for c in area(0).creatures}, {c.group for c in area(1).creatures}
    shared = ga & gb
    names = [c.group for c in both.creatures()]
    assert len(set(names)) == len(ga | gb)
    for g in shared:
        assert both._pack_size[both._pack_ix[g]] == names.count(g)


def test_a_cell_sleeps_and_wakes_unchanged():
    sim, (ka, kb) = new_sim((0, 1))
    sim.step(60)
    in_b = sorted((c.uid, c.x, c.y, c.hunger) for c in sim.creatures(kb))
    forage_b = sim.field("forage")[sim.cells[kb].lx // 4:, :].copy()
    n = len(sim)
    sim.deactivate(kb)
    assert len(sim) == n - len(in_b) and kb in sim.dormant
    sim.step(40)
    assert sim.activate(*kb) == kb
    assert sorted((c.uid, c.x, c.y, c.hunger) for c in sim.creatures(kb)) == in_b
    assert np.allclose(sim.field("forage")[sim.cells[kb].lx // 4:, :], forage_b)
    sim.step(5)


def test_party_scares_the_shy_and_draws_the_hostile():
    a = area()
    wv = world().config.world_voxels_x
    sim, _ = new_sim(predation=False, breeding=False)
    sim.step(20)
    land = [c for c in sim.creatures(layer=0) if A.BY_KEY[c.species].medium == A.LAND]
    for temper, closer in ((B.SHY, False), (B.HOSTILE, True)):
        got = tried = 0
        for c in [c for c in land if c.temper == temper and c.awake and c.roam >= 8][:12]:
            trial = LifeSim.restore(world(), sim.state(), sim.config)
            spot = next(((c.x + dx, c.y + dy) for dx, dy in ((3, 0), (-3, 0), (0, 3), (0, -3))
                         if 0 <= c.x + dx - a.origin[0] < 192 and 0 <= c.y + dy - a.origin[1] < 192), None)
            trial.set_actors([spot + (0,)])
            trial.step(6)
            now = next((k for k in trial.creatures() if k.uid == c.uid), None)
            if now is None:
                continue
            tried += 1
            d = np.hypot((now.x - spot[0] + wv // 2) % wv - wv // 2, now.y - spot[1])
            assert (now.x, now.y) != spot                          # nothing steps onto the party
            got += (d < 3) if closer else (d > 3)
        assert got >= 0.65 * tried, (temper, got, tried)


def test_remove_and_save_load():
    sim, (ka, kb) = new_sim((0, 1))
    sim.set_actors([(area().origin[0] + 50, area().origin[1] + 50)])
    sim.step(30)
    sim.deactivate(kb)
    victim = sim.creatures()[0]
    assert sim.remove(victim.uid) and not sim.remove(victim.uid)
    state = json.loads(json.dumps(sim.state()))                    # plain data, survives JSON
    twin = LifeSim.restore(world(), state)
    twin.activate(*kb)
    sim.activate(*kb)
    assert sim.step(40) == twin.step(40)
    assert [(c.uid, c.x, c.y, c.z) for c in sim.creatures()] == [(c.uid, c.x, c.y, c.z) for c in twin.creatures()]


def test_cells_must_not_overlap():
    sim, (key,) = new_sim()
    try:
        sim.activate(key[0] + 2, key[1], E_, E_)
    except ValueError:
        return
    raise AssertionError("overlapping cells were accepted")


def test_night_wakes_the_night_creatures():
    assert B.behavior_of("deer").active == B.DAY and B.behavior_of("zombie").active == B.NIGHT
    assert B.behavior_of("wolf").active == B.NIGHT and B.behavior_of("golem").active == B.ANY

    def moves(night):
        sim, _ = new_sim(predation=False, breeding=False)
        sim.set_night(night)
        before = {c.uid: (c.x, c.y) for c in sim.creatures()}
        out = {B.DAY: 0, B.NIGHT: 0}
        for _ in range(40):
            sim.step()
            for c in sim.creatures():
                if c.active in out and before[c.uid] != (c.x, c.y):
                    out[c.active] += 1
                    assert c.awake == (c.active == (B.NIGHT if night else B.DAY))
                before[c.uid] = (c.x, c.y)
        return out
    day, night = moves(False), moves(True)
    assert day[B.DAY] > 2 * night[B.DAY]
    if day[B.NIGHT] + night[B.NIGHT]:
        assert night[B.NIGHT] > day[B.NIGHT]


def test_advance_follows_a_clock_and_hostiles_near():
    sim, _ = new_sim(minutes_per_tick=2.0)
    sim.advance(5, night=True)
    assert sim.tick == 2 and sim.night
    sim.advance(1)
    assert sim.tick == 3
    c = next(c for c in sim.creatures(layer=0) if c.temper == B.HOSTILE)
    near = sim.hostiles_near(c.x + 2, c.y, 10)
    assert c.uid in [k.uid for k in near] and all(k.temper == B.HOSTILE and k.layer == 0 for k in near)
    assert sim.hostiles_near(c.x + 2, c.y, 0.5) == [] or sim.hostiles_near(c.x + 2, c.y, 0.5)[0].uid != c.uid


def wipe(sim, group):
    for c in [c for c in sim.creatures() if c.group == group]:
        assert sim.remove(c.uid)


def test_beaten_pack_returns_after_a_day_in_the_start_cell_out_of_sight():
    sim, _ = new_sim(predation=False, breeding=False)
    group = next(c.group for c in sim.creatures(layer=0) if c.temper == B.HOSTILE)
    pack = [c for c in sim.creatures() if c.group == group]
    home = pack[0].home
    wipe(sim, group)
    n = len(sim)
    assert sim.advance(0.9 * 24 * 60, max_ticks=5) == [] and len(sim) == n
    sim.set_actors([(*home, 0)])                                     # the party stands on the spot: nothing appears
    assert sim.advance(12 * 60, max_ticks=5) == [] and len(sim) == n
    sim.set_actors([])
    back = sim.advance(60, max_ticks=5)
    assert [(e["type"], e["pack"], e["count"]) for e in back] == [("return", group, len(pack))]
    now = [c for c in sim.creatures() if c.group == group]
    assert sorted(c.home for c in now) == sorted(c.home for c in pack)
    assert not {c.uid for c in now} & {c.uid for c in pack}
    assert sim.advance(5 * 24 * 60, max_ticks=5) == []               # once is enough
    wipe(sim, group)                                                 # and it can be beaten again
    assert [e["type"] for e in sim.advance(1.1 * 24 * 60, max_ticks=0)] == ["return"]


def test_beaten_pack_returns_after_three_days_elsewhere():
    sim = LifeSim(world(), SimConfig(predation=False, breeding=False))
    sim.activate(0, 0, area=area(1, 0))                              # a wild cell
    group = next(c.group for c in sim.creatures(layer=0) if c.temper == B.HOSTILE)
    wipe(sim, group)
    assert sim.advance(2.9 * 24 * 60, max_ticks=0) == []
    assert [(e["type"], e["pack"]) for e in sim.advance(0.2 * 24 * 60, max_ticks=0)] == [("return", group)]


def test_lost_members_return_but_never_when_switched_off():
    sim, _ = new_sim(predation=False, breeding=False)
    group = next(g for g, cs in area().packs().items()
                 if len(cs) > 1 and B.behavior_of(cs[0].species).temper == B.HOSTILE)
    size = len(area().packs()[group])
    sim.remove(next(c.uid for c in sim.creatures() if c.group == group))
    sim.advance(3.1 * 24 * 60, max_ticks=0)
    assert sum(c.group == group for c in sim.creatures()) == size
    never, _ = new_sim(predation=False, breeding=False, respawn_days=0, respawn_days_start=0)
    wipe(never, group)
    never.advance(30 * 24 * 60, max_ticks=0)
    assert not any(c.group == group for c in never.creatures())


def test_losses_survive_sleep_and_saving():
    sim, (ka, kb) = new_sim((0, 1), predation=False, breeding=False)
    inside = {c.group for c in area(1).creatures} - {c.group for c in area(0).creatures}
    group = next(c.group for c in sim.creatures(kb) if c.group in inside)
    size = sum(c.group == group for c in sim.creatures())
    wipe(sim, group)
    sim.deactivate(kb)
    sim.advance(4 * 24 * 60, max_ticks=0)
    assert not any(c.group == group for c in sim.creatures())        # its cell sleeps
    twin = LifeSim.restore(world(), json.loads(json.dumps(sim.state())), sim.config)
    twin.advance(60, max_ticks=0)                                    # nobody knows yet who lived in the sleeping cell
    sim.advance(60, max_ticks=0)
    assert twin._losses == sim._losses != {}
    for s in (sim, twin):
        s.activate(*kb)
        s.advance(60, max_ticks=0)
        assert sum(c.group == group for c in s.creatures()) == size
    assert [(c.uid, c.x, c.y) for c in sim.creatures()] == [(c.uid, c.x, c.y) for c in twin.creatures()]


def test_town_walls_stop_creatures_and_the_way_home_leads_through_a_gate():
    w = generate_world(WorldConfig.preset("smaller", seed=7))
    S = w.config.region_tile_voxels
    site = next(s for s in w.sites if s.ruined is None and any(st.kind == "wall" for st in w.structures(s.id)))
    walls = [st for st in w.structures(site.id) if st.kind == "wall"]
    x0, y0, n = min(st.x for st in walls), min(st.y for st in walls), w.site_plan(site.id).size
    sim = LifeSim(w, SimConfig(roam_scale=0.1, breeding=False, respawn_days=0))
    sim.activate(x0 // S - 2, y0 // S - 2, n // S + 4, n // S + 4, level=1)
    a = sim._a
    who = np.nonzero(a["dom"] == LAND)[0][0]
    keep = np.arange(len(a["uid"])) == who
    sim._a = {k: v[keep] for k, v in a.items()}
    sim._a["hx"][0], sim._a["hy"][0] = x0 + n // 2 - 8, y0 + n + 14      # it lives in the south and has strayed into the town
    sim._a["gx"][0], sim._a["gy"][0] = x0 + n // 2 - 8, y0 + n - 3
    for _ in range(600):
        sim.step()
        x, y = int(sim._a["gx"][0]) - x0, int(sim._a["gy"][0]) - y0
        assert not any(st.covers(x + x0, y + y0) for st in walls)
        if y >= n:
            break
    assert y >= n
    sim._a["gx"][0], sim._a["gy"][0] = x0 + 4, y0 + n - 1            # on top of the wall: it climbs down
    for _ in range(200):
        sim.step()
    assert not any(st.covers(int(sim._a["gx"][0]), int(sim._a["gy"][0])) for st in walls)


# ------------------------------------------------------- the party and its followers
def place(sim, species, gap, party):
    """Turn some creature of the land into one of ``species``, ``gap`` steps east of the party. Returns its uid."""
    a = sim._a
    i = int(np.nonzero(a["dom"] == LAND)[0][0])
    x, y = party[0] + gap, party[1]
    a["sp"][i], a["lv"][i] = sim._sp_ix[species], 0
    a["gx"][i] = a["hx"][i] = x
    a["gy"][i] = a["hy"][i] = y
    a["pack"][i] = sim._pack("test:" + species)
    return int(a["uid"][i])


def field_sim(**cfg):
    """A sim with nothing in it but one creature, on flat ground without walls, and the party in the middle."""
    sim, _ = new_sim(predation=False, breeding=False, respawn_days=0, respawn_days_start=0, **cfg)
    sim._stand[LAND] = 100
    sim._wall[:] = False
    W, H = sim._size
    party = int(sim._global_x(W // 3)), H // 2 + sim._oy
    keep = np.nonzero(sim._a["dom"] == LAND)[0][:1]
    sim._a = {k: v[keep] for k, v in sim._a.items()}
    sim.set_actors([(*party, 0)])
    return sim, party


def the_one(sim):
    return sim.creatures()[0]


def test_a_hunter_stays_on_the_trail_and_only_speed_shakes_it_off():
    ends = {}
    for speed in (4, 30):
        sim, (x, y) = field_sim()
        uid = place(sim, "wolf", 3, (x, y))
        assert not the_one(sim).attacks and not sim.followers()         # a wolf does not come for the party by itself
        sim.follow([uid])
        assert [f.nature for f in sim.followers()] == [B.STALKER] and not the_one(sim).attacks      # the head start
        sim.party_speed = speed
        for _ in range(80):                                             # the party walks away
            x += 1
            sim.set_actors([(x, y, 0)])
            sim.step()
        ends[speed] = sim.followers()
    slow_party, fast_party = ends[4], ends[30]
    assert slow_party and slow_party[0].distance <= 3 and slow_party[0].creatures[0].attacks
    assert not fast_party or fast_party[0].distance > slow_party[0].distance + 5


def test_monsters_far_below_the_party_keep_away():
    for species, nature in (("ogre", B.TERRITORIAL), ("orc", B.NORMAL), ("rogue", B.STALKER)):
        assert B.nature_of(species) == nature
        sim, (x, y) = field_sim()
        uid = place(sim, species, 2, (x, y))
        level = the_one(sim).level
        for above, comes in ((7, True), (8, nature == B.STALKER)):
            sim.party_level = level + above
            assert the_one(sim).attacks == comes, (species, above)
            sim.step()
            assert (the_one(sim).mood == "chase") == comes or not the_one(sim).awake
            assert bool(sim.hostiles_near(x, y, 10)) == comes
        sim.follow([uid])                                               # attacked and in good shape, it comes after all
        sim.time += 10
        assert the_one(sim).attacks
        sim, (x, y) = field_sim(overawed_levels=0)
        place(sim, species, 2, (x, y))
        sim.party_level = 50
        assert the_one(sim).attacks                                     # switched off


def test_a_hunter_finds_the_gate_in_a_wall():
    sim, (x, y) = field_sim()
    uid = place(sim, "wolf", 12, (x, y))
    lx, ly = (int(v) for v in sim._local(x + 5, y))
    sim._wall[lx, :] = True
    sim._wall[lx, ly + 15] = False                                      # the gate
    sim.follow([uid])
    sim.step(70)
    assert sim.followers()[0].distance <= 2


def test_a_territorial_creature_attacks_in_its_territory_and_stops_at_the_edge():
    sim, (x, y) = field_sim()
    place(sim, "troll", 30, (x, y))                                     # far beyond its senses, but 24 + 16 are its own
    assert B.behavior_of("troll").senses < 30 and not sim.night
    sim.set_night(True)
    sim.step(60)
    assert the_one(sim).mood == "chase" and abs(the_one(sim).x - x) <= 2
    home = the_one(sim).home[0]
    for k in range(60):
        sim.set_actors([(x - k, y, 0)])
        sim.step()
    assert abs(the_one(sim).x - home) <= 41
    sim.set_actors([(x, y, 0)])
    sim.wound(the_one(sim).uid, 0.9)                                    # badly hurt it keeps away
    assert not the_one(sim).attacks
    sim.advance(60 * 13, max_ticks=1)
    assert the_one(sim).hurt == 0 and the_one(sim).attacks


def test_followers_and_wounds_are_saved():
    sim, (x, y) = field_sim()
    uid = place(sim, "wolf", 5, (x, y))
    sim.follow([uid])
    sim.wound(uid, 0.5)
    data = json.loads(json.dumps(sim.state()))
    again = LifeSim.restore(world(), data)
    assert [f.uids for f in again.followers()] == [[uid]] and again.creatures()[0].hurt == 0.5
    sim.forget([uid])
    assert not sim.followers() and not the_one(sim).attacks
    for k in ("hurt", "calm", "trail"):                                 # a save from before followers
        del data["agents"][k]
    assert not LifeSim.restore(world(), data).followers()
