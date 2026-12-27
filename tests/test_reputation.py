"""Reputation: what peoples, towns, sects and organizations think of the party, and what comes of it."""
from types import SimpleNamespace

import pytest

from gameui import save
from gameui.game import Game
from worldgen import WorldConfig, generate_world
from worldgen.data.factions import FACTION_BY_KEY, FACTIONS, RANKS
from worldgen.play import GameClock, Guards, Reputation, ServiceBook, ShopError, Strongholds, halls, people_of, settlement_tier
from worldgen.play.reputation import BLOOD, ECHO, HALF, PEOPLES, REPUTATION_RULES as RULES
from worldgen.play.standing import word
from worldgen.quests import BOARD_KINDS, LETTER, Quest

DAY = 24 * 60


@pytest.fixture(scope="module")
def world():
    return generate_world(WorldConfig.preset("pocket", seed=7))        # elves and Yao


@pytest.fixture(autouse=True)
def saves(tmp_path, monkeypatch):
    monkeypatch.setenv("WORLDGEN_SAVES", str(tmp_path / "saves"))


def _party(*races, level=1):
    return [SimpleNamespace(race=r, level=level, alive=True, gold=0) for r in races]


def _rep(world, *races, level=1):
    clock = GameClock()
    guards = Guards(world, clock, Strongholds(world, clock)) if world is not None else None
    party = _party(*races, level=level)
    return Reputation(world, clock, guards, lambda: party)


def _place(world, people, tier=1):
    return next(s for s in world.sites if s.race and people_of(s.race) == people and settlement_tier(s) >= tier and s.kind != "stronghold")


def _quest(site, **more):
    return Quest(1, "hunt", site.id, site.id, "t", "t", 3, 100, 0, **more)


# --------------------------------------------------------------- birth ----
def test_peoples_look_at_each_other_as_marcus_said():
    assert BLOOD["elf", "dwarf"] == BLOOD["dwarf", "elf"] == min(BLOOD.values())                        # they hate each other
    assert BLOOD["elf", "yao"] > 0 and BLOOD["dwarf", "human"] > 0                                      # accepted
    assert BLOOD.get(("elf", "human"), 0) == BLOOD.get(("dwarf", "yao"), 0) == 0                         # neutral
    assert -20 < BLOOD["human", "yao"] == BLOOD["yao", "human"] < 0                                     # a light distrust
    others = [p for p in PEOPLES if p != HALF]
    assert all(BLOOD[p, HALF] < 0 and BLOOD[HALF, p] < 0 for p in others) and BLOOD[HALF, HALF] > 0
    assert all(b >= RULES.closed for b in BLOOD.values()), "birth alone never closes a door"


def test_a_mixed_party_is_judged_by_the_mean(world):
    town = _place(world, "elf").id
    assert _rep(world, "dwarf", "dwarf").town(town) == -40
    assert _rep(world, "dwarf", "human").town(town) == -20
    assert _rep(world, "half_elf").town(town) == -20
    assert _rep(world, "half_elf").people(HALF) == 20 and _rep(world, "yao").people(HALF) == -20


# --------------------------------------------------------------- deeds ----
def test_help_for_elves_costs_with_dwarves_and_the_other_way_round(world):
    rep = _rep(world, "human")
    town = _place(world, "elf")
    before = {p: rep.people(p) for p in PEOPLES}
    rep.paid(_quest(town))
    now = {p: rep.people(p) for p in PEOPLES}
    assert rep.town(town.id) == round(before["elf"] + 10 + 3) and now["elf"] == before["elf"] + 3
    assert now["dwarf"] < before["dwarf"] and now["yao"] > before["yao"] and now[HALF] == before[HALF]
    assert "Reputation: " in rep.news()[0] and not rep.news()
    other = _rep(world, "human")
    other.change_people("dwarf", 10)
    assert other.people("elf") == -6
    other.change_people("dwarf", -10)
    assert other.people("elf") == 0


def test_side_effects_alone_stop_at_a_limit(world):
    rep = _rep(world, "human")
    for _ in range(80):
        rep.change_people("elf", 5)
    assert rep.people("elf") == 100 and rep.peoples["dwarf"] == -RULES.aside_most
    rep.change_people("dwarf", -30)                        # a deed goes on from there ...
    rep.change_people("elf", -5)
    rep.change_people("elf", 5)
    assert rep.peoples["dwarf"] == -67                     # ... and an echo does not undo what is beyond the limit


def test_every_echo_is_between_known_peoples():
    assert all(a in PEOPLES and b in PEOPLES and a != b and -1 < v < 1 for (a, b), v in ECHO.items())


def test_dead_guards_anger_the_people_of_the_town(world):
    rep = _rep(world, "human")
    town = _place(world, "elf")
    rep.guards.change(town.id, -40)
    assert rep.peoples["elf"] == -12 and rep.peoples["dwarf"] == pytest.approx(7.2)
    assert rep.town(town.id) == -52 and "does not serve" in rep.guards.refusal(town.id)
    rep.clock.advance(4 * DAY)
    assert rep.peoples["elf"] == -12 and rep.people("elf") == -11              # a people forgets slowly, a town faster
    assert rep.guards.refusal(town.id) is None


def test_strongholds_look_at_the_people_too(world):
    rep = _rep(world, "dwarf")
    site = next((s for s in rep.guards.keeps.sites.values() if people_of(s.race) == "elf"), None)
    if site is None:
        pytest.skip("no elven stronghold in this world")
    assert rep.guards.keeps.standing(site.id) == rep.town(site.id) == -40


# -------------------------------------------------------------- prices ----
def test_standing_moves_prices_but_trading_in_circles_never_pays(world):
    town = _place(world, "elf", 2)

    def shop(rep):
        book = ServiceBook(world, rep.clock)
        book.terms = rep.terms
        return book.at(town).shop("general"), book.at(town).inn
    plain, inn = shop(_rep(world, "human"))
    hated, dear = shop(_rep(world, "dwarf"))
    rep = _rep(world, "human", level=50)
    rep.guards.change(town.id, 100), rep.change_people("elf", 100)
    rep.joined = {"organization": "jade_scale"}
    rep.factions["jade_scale"] = 100
    loved, _ = shop(rep)
    key = max(plain.stock, key=lambda k: plain.price(k))
    assert hated.price(key) > plain.price(key) > loved.price(key)
    assert hated.offer("dagger") <= plain.offer("dagger") <= loved.offer("dagger")
    assert dear.price("room", _party("dwarf")) > inn.price("room", _party("human")) > 0
    buy, sell = rep.terms(loved)
    assert buy >= RULES.cheapest and sell <= RULES.pays_most and RULES.cheapest * 0.92 > 0.5 * RULES.pays_most * 1.08


def test_half_people_have_a_door_of_their_own(world):
    town = _place(world, "elf", 2)
    market = SimpleNamespace(settlement=town.id, race="half_elf", kind="general")
    rep = _rep(world, "half_elf")
    assert rep.in_quarter(market) and rep.with_service(market) == 20 and rep.town(town.id) == -20
    rep.guards.change(town.id, -60)
    assert rep.guards.refusal(town.id) and rep.refusal(market) is None
    rep.paid(_quest(town, data={"people": "half_elf"}))
    assert rep.quarters[town.id] == 10 and rep.peoples[HALF] == 3
    stranger = _rep(world, "elf")
    stranger.change_quarter(town.id, -40)
    with pytest.raises(ShopError, match="half people"):
        stranger.admit(market)


# ------------------------------------------------------------ factions ----
def test_the_factions_fit_together():
    for f in FACTIONS:
        assert f.people in PEOPLES and set(f.work) <= set(BOARD_KINDS)
        assert "%" in _rep(None).benefit(f.key, 2)
        assert not f.rival or FACTION_BY_KEY[f.rival].rival == f.key and FACTION_BY_KEY[f.rival].kind == f.kind
        assert len(RANKS[f.kind]) == len(RULES.ranks)
    assert {f.people for f in FACTIONS} == {"human", "dwarf", "elf", "yao", HALF}


@pytest.mark.parametrize("seed", [7, 11])
def test_every_faction_has_a_hall_and_no_rival_next_door(seed):
    w = generate_world(WorldConfig.preset("pocket", seed=seed))
    found = halls(w)
    assert {k for keys in found.values() for k in keys} == set(FACTION_BY_KEY)
    for keys in found.values():
        assert len(set(keys)) == len(keys) and not any(FACTION_BY_KEY[k].rival in keys for k in keys)
    del w._halls
    assert halls(w) == found


def test_the_way_up_in_a_sect(world):
    rep = _rep(world, "human", level=30)
    with pytest.raises(ShopError, match="standing of 25"):
        rep.join("cloud_sword")
    hall = _place(world, "elf")
    work = _quest(hall, faction="cloud_sword")
    rivals = rep.faction("nine_tails")
    for _ in range(2):
        rep.paid(work)
    assert rep.faction("cloud_sword") == pytest.approx(10 + 12 + 3.6)       # work, and humans hear of it
    assert rep.faction("nine_tails") < rivals
    rep.join("cloud_sword")
    assert rep.rank("cloud_sword") == 1 and rep.title("cloud_sword") == "Outer Disciple"
    with pytest.raises(ShopError, match="already belongs"):
        rep.factions["iron_bone"] = 100
        rep.join("iron_bone")
    rep.factions["jade_scale"] = 30
    rep.join("jade_scale")                                 # one organization beside the sect
    for _ in range(12):
        rep.paid(work)
    assert rep.rank("cloud_sword") == 4 and rep.terms(SimpleNamespace(settlement=hall.id, race="", kind="school"))[0] < 0.85
    gold = rep.wage("cloud_sword")
    assert gold == 20 * 4 * 30
    rep.take_wage("cloud_sword")
    assert rep.members()[0].gold == gold and rep.wage("cloud_sword") == 0
    rep.paid(work)
    assert rep.wage("cloud_sword") == 0                    # one a week
    rep.clock.advance(7 * DAY)
    assert rep.wage("cloud_sword") == gold
    rep.change_faction("cloud_sword", -100)
    assert rep.rank("cloud_sword") in (0, 1)
    rep.change_faction("cloud_sword", -100)
    assert rep.rank("cloud_sword") == 0 and "sect" not in rep.joined and any("casts" in line for line in rep.news())


def test_a_low_level_holds_the_rank_down(world):
    rep = _rep(world, "human", level=3)
    rep.factions["cloud_sword"] = 100
    rep.join("cloud_sword")
    assert rep.rank("cloud_sword") == 1


def test_envoys_soften_bad_blood(world):
    rep = _rep(world, "dwarf", level=30)
    assert rep.blood("elf") == -40
    rep.factions["nine_tails"] = 100
    rep.join("nine_tails")
    assert rep.rank("nine_tails") == 4 and rep.blood("elf") == pytest.approx(-16) and rep.blood("dwarf") == 10


# ---------------------------------------------------------------- game ----
@pytest.fixture(scope="module")
def played(world):
    return Game(world)


def test_a_hall_in_the_game(world, played):
    from gameui.app import App, TABS
    g = played
    site, keys = next((world.sites[i], k) for i, k in sorted(halls(world).items()) if len(k) > 1)
    g.x, g.y = (site.x * g.cfg.voxels_per_tile, site.y * g.cfg.voxels_per_tile)
    g.town, g.town_service = g.book.at(site), "hall:" + keys[0]
    app = App(g)
    app.tab = TABS.index("Reputation")
    app.draw()
    work = g.hall_work()
    assert g.hall() == keys[0] and work and all(q.faction == keys[0] for q in work)
    assert not {q.id for q in work} & {q.id for q in g.notices()}
    q = next(q for q in work if q.kind != LETTER)
    g.take_quest(q.id)
    assert FACTION_BY_KEY[keys[0]].name in g.payer_name(q)
    before = g.reputation.faction(keys[0])
    q.kind, q.progress, q.count = "hunt", 1, 1
    assert g.desk(q) == g.town_service
    app.draw()
    g.claim_quest(q.id)
    assert g.reputation.faction(keys[0]) > before + RULES.task and any(line.startswith("Reputation:") for line in g.log[-4:])
    g.reputation.factions[keys[0]] = 60
    g.join_faction()
    assert g.reputation.rank(keys[0]) == 1
    app.draw()
    gold = g.party_gold()
    g.join_faction()                                        # the same button pays the wage
    assert g.party_gold() == gold + 20 * g.party_level()
    for _ in range(12):
        app.rep_scroll += 3
        app.draw()
    lost = g.hall_work()[0]
    g.take_quest(lost.id)
    standing = g.reputation.faction(keys[0])
    g.drop_quest(lost.id)
    assert g.reputation.faction(keys[0]) < standing + RULES.failed + 1
    g.town = None
    again = save.restore(save.to_dict(g), world)
    assert again.reputation.to_dict() == g.reputation.to_dict() and again.quests.to_dict() == g.quests.to_dict()
    old = save.to_dict(g)
    del old["reputation"]
    assert save.restore(old, world).reputation.joined == {}


@pytest.fixture(scope="module")
def mixed():
    return generate_world(WorldConfig.preset("smaller", seed=2))            # has towns with a quarter of half people


def test_the_market_of_a_real_quarter(mixed):
    from gameui.app import App, TABS
    site = next(s for s in mixed.sites if s.quarter)
    g = Game(mixed)
    g.town = g.book.at(site)
    market = next(sh for sh in g.town.shops if sh.quarter)
    shop = next(sh for sh in g.town.shops if not sh.quarter)
    rep = g.reputation
    assert rep.in_quarter(market) and not rep.in_quarter(shop)
    rep.guards.change(site.id, -100)
    app, g.town_service = App(g), market.id
    app.tab = TABS.index("Reputation")
    app.draw()
    before = g.party_gold()
    key = min(market.stock, key=lambda k: market.price(k))
    g.trade(key)
    assert g.party_gold() < before
    g.town_service = shop.id
    g.trade(min(shop.stock, key=lambda k: shop.price(k)))
    assert "does not serve" in g.log[-1]
    rep.change_quarter(site.id, -100)
    g.town_service = market.id
    app.draw()
    g.trade(key)
    assert "want nothing to do" in g.log[-1]


def test_a_fair_town_forgives_half_of_it(mixed):
    for how, malus in (("fair", -10), ("low", -20)):
        site = next((s for s in mixed.sites if s.quarter == how), None)
        if site is not None:
            assert _rep(mixed, "half_yao").town(site.id) == malus


def test_words_for_standings():
    assert [word(s) for s in (-100, -50, -30, -1, 0, 1, 25, 50, 80)] == [
        "turned away", "turned away", "disliked", "distrusted", "neutral", "accepted", "trusted", "honoured", "revered"]
