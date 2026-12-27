"""Strongholds: where they stand, the pledge, the assaults, the standing, and the way through the game screen."""
import json
import random

import pytest

from worldgen import WorldConfig, generate_world
from worldgen.layout import service_buildings
from worldgen.play import GameClock, ServiceBook, ShopError, Strongholds, Waystones, trainers
from worldgen.play.strongholds import CALM, FALLEN, SIEGE, WARNED
from worldgen.stages.danger import _apart, reachable
from worldgen.stages.strongholds import RULES, strongholds
from gameui import combat, save
from gameui.game import Game
from gameui.party import default_party

DAY = 24 * 60


@pytest.fixture(scope="module")
def worlds():
    return {s: generate_world(WorldConfig.preset("smaller", seed=s)) for s in (1, 6, 7)}


@pytest.fixture(scope="module")
def world():
    return generate_world(WorldConfig.preset("pocket", seed=7))


@pytest.fixture(autouse=True)
def saves(tmp_path, monkeypatch):
    monkeypatch.setenv("WORLDGEN_SAVES", str(tmp_path / "saves"))


@pytest.fixture()
def keeps(world):
    """The strongholds of a world with the party in the first of them, and its id."""
    clock = GameClock()
    k = Strongholds(world, clock)
    clock.subscribe(lambda c, m: k.tick())
    site = strongholds(world)[0]
    k.arrive((site.x, site.y))
    k.news()
    return k, site.id


def _until(k, site, state, days=60):
    """Let days pass until a stronghold is in this state."""
    for _ in range(days * 24):
        if k.holds[site].state == state:
            return
        k.clock.advance(60)
    raise AssertionError(f"never {state}")


def _mighty(seed=1):
    party = default_party(seed)
    for m in party.members:
        m.rise_to(45, random.Random(seed))
        m.hp = m.max_hp
    return party


# ---------------------------------------------------------------- place ----
def test_strongholds_stand_near_every_high_heart_in_land_without_towns(worlds):
    for w in worlds.values():
        keeps, zones = strongholds(w), w.fields["danger"]
        assert keeps and all(zones[s.y, s.x] >= RULES.lowest for s in keeps)
        assert len({(s.x, s.y) for s in w.sites}) == len(w.sites)
        for x, y, tier in w.hearts:
            if tier >= 6:                             # around lower ones there may be nothing but villages
                assert min(_apart(w, (x, y), (s.x, s.y)) for s in keeps) <= RULES.share
        others = [s for s in w.sites if s.kind != "stronghold"]
        assert [s.id for s in others] == list(range(len(others)))       # they come last, so no other site changes its id


def test_a_stronghold_offers_what_a_base_needs(worlds):
    w = worlds[7]
    book, stones = ServiceBook(w), Waystones(w)
    for s in strongholds(w):
        services = book.at(s)
        assert services.inn and services.temple and services.shop("alchemist") and services.shop("weapons")
        assert "inn" in service_buildings(w, s.id) and stones.of(s) is not None
        assert s.id not in trainers(w)
        assert reachable(w)[s.y, s.x]


def test_the_world_is_the_same_from_the_same_seed(world):
    again = generate_world(WorldConfig.preset("pocket", seed=7))
    assert [vars(s) for s in strongholds(again)] == [vars(s) for s in strongholds(world)]


# --------------------------------------------------------------- pledge ----
def test_pressure_gathers_and_brings_a_host(keeps):
    k, site = keeps
    h = k.holds[site]
    _until(k, site, WARNED)
    assert 4 * DAY < k.clock.minutes < 9 * DAY and not h.bound
    assert h.due - k.clock.minutes > 46 * 60
    assert any("host marches" in t for t in k.news())
    _until(k, site, SIEGE)
    with pytest.raises(ShopError, match="walls"):
        k.admit(site)


def test_clearing_the_land_keeps_the_hosts_away(keeps):
    k, site = keeps
    s = k.sites[site]
    for _ in range(60):
        k.clock.advance(DAY)
        k.beaten((s.x, s.y), "land")
        k.beaten((s.x, s.y), "dungeon")
        k.beaten((s.x, s.y), "dungeon")
    assert k.holds[site].assaults == 0
    before = k.holds[site].pressure
    far = next((x, y) for y in range(k.world.config.height) for x in range(k.world.config.width) if s not in k.near((x, y)))
    k.beaten(far, "boss")
    assert k.holds[site].pressure == before


def test_a_long_jump_in_time_ends_where_small_steps_do(world):
    def run(step):
        clock = GameClock()
        k = Strongholds(world, clock)
        clock.subscribe(lambda c, m: k.tick())
        s = strongholds(world)[0]
        k.arrive((s.x, s.y))
        for _ in range(80 * DAY // step):
            clock.advance(step)
        h = k.holds[s.id]
        return h.state, h.assaults, h.alone, h.ends, round(h.pressure)
    small, large = run(60), run(20 * DAY)
    assert small[:3] == large[:3] and abs(small[3] - large[3]) < 60 and abs(small[4] - large[4]) <= 1


def test_a_broken_pledge_costs_the_standing_until_the_gates_close(keeps):
    k, site = keeps
    h = k.holds[site]
    for n in (1, 2):
        while h.assaults < n:
            k.used(site)
            k.clock.advance(6 * 60)
        assert h.bound
        k.clock.advance(4 * DAY)
        if n == 1:
            assert h.standing == k.rules.broken and k.refusal(site) is None
            h.alone = 0                               # the walls hold in this test
    assert h.standing == 2 * k.rules.broken and h.state == CALM
    assert any("gates are closed" in t for t in k.news())
    with pytest.raises(ShopError, match="does not open"):
        k.admit(site)
    s = k.sites[site]
    for _ in range(10):
        k.beaten((s.x, s.y), "land")
    assert h.standing == -50 and k.refusal(site)
    k.beaten((s.x, s.y), "land")
    assert k.refusal(site) is None                    # the way back
    for _ in range(80):
        k.beaten((s.x, s.y), "land")
    assert h.standing == 0                            # but fame is only won on the walls


def test_who_never_used_it_or_left_long_ago_owes_nothing(keeps):
    k, site = keeps
    h = k.holds[site]
    k.used(site)
    k.arrive((0, 0))
    h.pressure = 0.0                                  # the next host comes after the pledge has run out
    _until(k, site, SIEGE)
    k.clock.advance(3 * DAY)
    assert h.alone == 1 and h.standing == 0


def test_a_garrison_left_alone_twice_falls_and_is_relieved(keeps):
    k, site = keeps
    h = k.holds[site]
    _until(k, site, FALLEN)
    assert h.assaults == 2
    with pytest.raises(ShopError, match="fallen"):
        k.admit(site)
    k.clock.advance((k.rules.relief_days + 1) * DAY)
    assert h.state == CALM and k.refusal(site) is None


# ---------------------------------------------------------------- fight ----
def _win(k, site, party):
    waves = 0
    while k.can_fight(site):
        fight = k.wave(site, party)
        assert max(m.template.level for g in fight.monsters.groups for m in g) <= k.wave_level(site, waves) + 3
        for g in fight.monsters.groups:
            for m in g:
                m.hp = 0
        waves += 1
        assert k.after_wave(site, party, True) == (waves == k.waves(site))
    return waves


def test_a_beaten_assault_pays_and_raises_the_standing(keeps):
    k, site = keeps
    party = _mighty()
    _until(k, site, SIEGE)
    gold = sum(m.gold for m in party.members)
    assert _win(k, site, party) == k.waves(site)
    h = k.holds[site]
    assert h.state == CALM and h.standing == k.rules.defended and h.alone == 0 and h.pressure == 0
    assert sum(m.gold for m in party.members) == gold + k.reward(site)


def test_a_wave_waits_only_for_a_short_time(keeps):
    k, site = keeps
    party = _mighty()
    k.used(site)
    k.holds[site].pressure = 95.0
    _until(k, site, SIEGE)
    k.wave(site, party)
    k.after_wave(site, party, True)
    k.clock.advance(k.rules.respite_minutes + 1)
    assert k.holds[site].state == CALM and k.holds[site].standing == k.rules.broken


def test_a_fallen_stronghold_can_be_retaken(keeps):
    k, site = keeps
    party = _mighty()
    _until(k, site, FALLEN)
    k.wave(site, party)
    k.after_wave(site, party, True)
    k.clock.advance(DAY)                              # the monsters recover
    k.wave(site, party)
    assert k.holds[site].waves_beaten == 0
    assert _win(k, site, party) == k.waves(site)
    assert k.holds[site].state == CALM and k.standing(site) == k.rules.retaken


def test_the_respite_heals_the_living_only(keeps):
    k, site = keeps
    party = _mighty()
    _until(k, site, SIEGE)
    a, b = party.members[:2]
    a.hp, b.hp = 1, 0
    b.add_condition("dead", -1)
    assert not b.alive
    k.wave(site, party)
    k.after_wave(site, party, True)
    assert a.hp >= a.max_hp * k.rules.respite and not b.alive


class _Quests:
    """Stands in for the quest log."""
    def __init__(self):
        self.open, self.done, self.failed = {}, [], []

    def give(self, kind, site, **kw):
        assert kw["id"] not in self.open
        self.open[kw["id"]] = type("Q", (), dict(kw, kind=kind))

    def get(self, qid):
        return self.open.get(qid)

    def finish(self, qid, party):
        self.done.append(self.open.pop(qid))
        return ["paid"]

    def fail(self, qid):
        self.failed.append(self.open.pop(qid))


def test_the_pledge_becomes_a_quest(keeps):
    k, site = keeps
    k.quests, party = _Quests(), _mighty()
    k.used(site)
    k.holds[site].pressure = 99.0
    _until(k, site, WARNED)
    (quest,) = k.quests.open.values()
    assert quest.kind == "defend" and quest.can_drop is False and quest.deadline == k.holds[site].ends
    _until(k, site, SIEGE)
    _win(k, site, party)
    assert k.quests.done == [quest] and not k.quests.open
    k.used(site)
    k.holds[site].pressure = 99.0
    _until(k, site, SIEGE)
    k.clock.advance(2 * DAY)
    assert len(k.quests.failed) == 1


# ----------------------------------------------------------------- game ----
def _at_the_gate(world, seed=1):
    site = strongholds(world)[0]
    g = Game(world, party=_mighty(seed), start_tile=(site.x, site.y))
    g.open_town()
    return g, site.id


def test_the_town_screen_of_a_stronghold(world):
    g, site = _at_the_gate(world)
    assert g.town_service == "keep" and g.keep["standing"] == round(g.reputation.regard_in(site))      # nothing done yet
    g.rpg.members[0].gold += 5000
    g.stay("common")
    h = g.keeps.holds[site]
    assert h.pledged_until > g.minutes
    h.standing = 40 - g.keep["standing"]
    g.leave_town()
    g.open_town()
    assert g.town.inn.free and g.town.inn.price("room", g.rpg) == 0
    h.standing = -60
    slept = g.minutes
    g.stay("common")
    assert g.minutes == slept and "does not open" in g.log[-1]
    assert g.can_save                                 # the waystone serves everybody


def test_a_defence_from_the_first_wave_to_the_last(world):
    g, site = _at_the_gate(world)
    h = g.keeps.holds[site]
    h.pressure = 100.0
    g.keeps.used(site)
    g.pass_time(1)
    assert h.state == WARNED and h.bound
    (quest,) = g.quests.open
    assert quest.kind == "defend" and not quest.can_drop and "arrives in" in g.quest_state(quest)
    g.pass_time(49 * 60)
    assert h.state == SIEGE
    waves = 0
    while h.state == SIEGE:
        g.town_service = "keep"
        g.defend()
        assert g.town is None and g.battle is not None and not g.can_pause
        for group in g.battle.enc.monsters.groups:
            for m in group:
                m.hp = 1
        rounds = 0
        while g.battle.state == combat.ONGOING and rounds < 400:
            rounds += 1
            verb = "fight" if "fight" in g.battle.verbs() else "parry"
            g.battle_events(g.battle.choose(verb))
            if g.battle.pending is not None:
                g.battle_events(g.battle.target(g.battle.pending.groups[0]))
        assert g.battle.state == combat.WON
        waves += 1
        g.end_battle()
        assert g.town is not None and g.town_service == "keep" and g.siege is None
        if waves == 1:                                # a save between two waves
            data = json.loads(json.dumps(save.to_dict(g), default=lambda v: v.item()))
            again = save.restore(data, world)
            assert again.keeps.holds[site] == h
            assert again.keeps.quests is again.quests and again.quests.get(quest.id) is not None
    assert not g.quests.open and g.quests.finished == 1 and any("receives" in t for t in g.log)
    assert waves == g.keeps.waves(site) and h.standing == g.keeps.rules.defended


def test_a_missed_defence_loses_the_quest_and_the_standing(world):
    g, site = _at_the_gate(world)
    h = g.keeps.holds[site]
    h.pressure = 100.0
    g.keeps.used(site)
    g.pass_time(1)
    assert g.quests.open
    for _ in range(80):
        g.pass_time(60)
    assert not g.quests.open and g.quests.finished == 0 and h.standing == g.keeps.rules.broken


def test_saves_from_before_the_strongholds_still_load(world):
    g, site = _at_the_gate(world)
    data = json.loads(json.dumps(save.to_dict(g), default=lambda v: v.item()))
    del data["keeps"]
    tile = world.sites[site].x, world.sites[site].y
    data["stones"] = {"touched": {f"w{tile[0]},{tile[1]}": 5}}
    old = save.restore(data, world)
    assert old.keeps.holds == {} and list(old.stones.touched) == [f"s{site}"]
    old.pass_time(1)
    assert site in old.keeps.holds


def test_the_screen_draws_every_state_of_a_stronghold(world, monkeypatch):
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    pytest.importorskip("pygame")
    from gameui.app import App
    g, site = _at_the_gate(world)
    app, h = App(g, (1280, 800)), g.keeps.holds[site]
    for state in (CALM, WARNED, SIEGE, FALLEN):
        h.state, h.due, h.ends = state, g.minutes + 600, g.minutes + 1200
        app.draw()
    h.state, h.standing = CALM, -80
    app.draw()
    g.leave_town()
    g.toggle_map()
    app.draw()
