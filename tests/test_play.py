"""Clock, resting, inns and shops (worldgen.play)."""
import random
from types import SimpleNamespace

import pytest

from worldgen import WorldConfig, generate_world
from worldgen.play import (CITY_ROOMS, GameClock, ServiceBook, Shop, ShopError, ambush_chance, camp, fade_poison, pay, pool_gold,
                           services_for, settlement_tier, share_gold, shop_kind_of, sleep, supplies, total_gold)
from worldgen.play.shops import MAX_ITEM_LEVEL, bundle_of, held, item_level
from worldgen.rpg import ITEMS, create_party
from worldgen.rpg import rules as R
from worldgen.rpg.items import item


@pytest.fixture(scope="module")
def world():
    return generate_world(WorldConfig.preset("pocket", seed=7))


@pytest.fixture
def party():
    p = create_party([("Brenna", "dwarf", "fighter"), ("Sil", "elf", "mage"), ("Ol", "human", "priest"),
                      ("Pip", "hobbit", "thief")], seed=7)
    for m in p.members:
        m.gold = 300
    return p


def place(rank, sid=1, **kw):
    return SimpleNamespace(id=sid, name=f"Test{rank.title()}", kind=rank, rank=rank, population=500, race="human",
                           ruined=None, x=0, y=0, **kw)


def hurt(party):
    for m in party.members:
        m.hp = 1
        m.stamina = 1
        for realm in m.sp:
            m.sp[realm][0] = 0


# ---------------------------------------------------------------- clock ----
def test_clock_counts_days_hours_and_phases():
    c = GameClock()
    assert (c.day, c.hour, c.minute, c.phase) == (1, 8, 0, "day") and c.label() == "Day 1, 08:00"
    assert c.light == 1.0 and not c.is_night
    assert c.advance(11 * 60) == ["dusk"] and c.phase == "dusk" and 0.15 < c.light <= 1.0
    assert c.advance(3 * 60) == ["night"] and c.is_night and c.is_dark and c.light == 0.15
    assert c.advance(24 * 60) == ["dawn", "day", "dusk", "night"]
    assert (c.day, c.hour) == (2, 22)
    assert c.minutes_until(7) == 9 * 60 and c.minutes_until(22) == 24 * 60
    assert c.advance_to(7) == 9 * 60 and (c.day, c.hour, c.phase) == (3, 7, "day")
    with pytest.raises(ValueError):
        c.advance(-1)
    assert GameClock.from_dict(c.to_dict()).minutes == c.minutes


def test_three_nights_of_a_month_have_no_moon():
    dark = [n for n in range(56) if GameClock(minutes=(n * 24 + 23) * 60).is_moonless]
    assert dark == [13, 14, 15, 41, 42, 43]
    evening, small_hours = GameClock(minutes=(13 * 24 + 23) * 60), GameClock(minutes=(16 * 24 + 3) * 60)       # one night, two dates
    assert evening.darkness == small_hours.darkness == 2 and evening.light == small_hours.light == 0.05
    assert GameClock(minutes=(14 * 24 + 12) * 60).darkness == 0 and GameClock(minutes=23 * 60).darkness == 1


def test_clock_tells_its_listeners():
    c, seen = GameClock(), []
    fn = c.subscribe(lambda clock, minutes: seen.append((clock.hour, minutes)))
    c.advance(60)
    c.advance(0)
    c.unsubscribe(fn)
    c.advance(60)
    assert seen == [(9, 60)]


# ----------------------------------------------------------------- rest ----
def test_safe_sleep_restores_mana_and_stamina_fully_and_hp_by_quality(party):
    for m in party.members:
        m.max_hp = 40
    hurt(party)
    c = GameClock()
    r = sleep(party, c, safe=True, quality=1.0)
    assert r.hours == 8 and not r.interrupted and c.hour == 16
    for m in party.members:
        assert m.stamina == m.max_stamina
        assert all(cur == top for cur, top in m.sp.values())
        assert 1 < m.hp < m.max_hp
        assert r.restored[m.name]["hp"] == m.hp - 1
    hurt(party)
    sleep(party, GameClock(), safe=True, quality=4.0)
    assert all(m.hp == m.max_hp for m in party.members)


def test_short_rest_restores_part(party):
    hurt(party)
    mage = party.members[1]
    top = max(v[1] for v in mage.sp.values())
    sleep(party, GameClock(), hours=2, safe=True)
    assert 0 < max(v[0] for v in mage.sp.values()) < top
    assert 1 < mage.stamina < mage.max_stamina


def test_poison_stops_healing_and_sleep_clears_lesser_conditions(party):
    hurt(party)
    a, b = party.members[0], party.members[1]
    a.add_condition(R.POISONED, R.PERMANENT)
    b.add_condition(R.AFRAID, 5)
    sleep(party, GameClock(), safe=True)
    assert a.hp == 1 and a.has(R.POISONED)
    assert not b.has(R.AFRAID) and b.hp > 1


def test_the_dead_do_not_rest(party):
    dead = party.members[3]
    dead.hp = 0
    dead.add_condition(R.DEAD, R.PERMANENT) if dead.alive else None
    dead.die()
    sleep(party, GameClock(), safe=True, quality=4)
    assert not dead.alive and dead.hp == 0


def test_ambush_chance_grows_with_danger_night_and_neighbours():
    assert ambush_chance(1) < ambush_chance(5) < ambush_chance(5, night=True) < ambush_chance(5, night=True, near=True)
    assert ambush_chance(20) == ambush_chance(50)               # capped
    assert ambush_chance(5, settled=True) < ambush_chance(5)


def test_camping_outside_can_be_ambushed_and_inns_never(world, party):
    tile = next((s.x, s.y) for s in world.sites)
    ambushed, hours = 0, []
    for i in range(120):
        hurt(party)
        for m in party.members:
            m.conditions.clear()
        c = GameClock(21 * 60)
        r = camp(party, c, world=world, tile=tile, danger=4, rng=random.Random(i))
        assert c.minutes == 21 * 60 + r.hours * 60
        if r.interrupted:
            ambushed += 1
            hours.append(r.hours)
            assert r.hours < 8 and r.ambush.creatures and r.ambush.source == "wandering"
            assert all(ch.has(R.ASLEEP) for ch in r.ambush.asleep)
            assert any("Ambush" in line for line in r.log)
            fight = r.encounter(party, seed=i)
            assert fight.monsters.standing
        else:
            assert r.hours == 8
    assert 20 < ambushed < 110                 # a real risk, not a certainty
    assert min(hours) == 0 or min(hours) < 4   # it can happen early in the night
    for i in range(40):
        assert not sleep(party, GameClock(21 * 60), safe=True, danger=20, world=world, tile=tile,
                         rng=random.Random(i)).interrupted


def test_nearby_hostiles_are_the_ones_that_attack(party):
    wolves = [SimpleNamespace(species="wolf", level=2, group="pack1") for _ in range(3)]
    deer = [SimpleNamespace(species="deer", level=1, group="herd")]
    from worldgen.data import fauna
    hostile = next(c for c in fauna.FAUNA if not c.benign and c.medium == "land")
    pack = [SimpleNamespace(species=hostile.key, level=hostile.level, group="g7") for _ in range(3)]
    other = [SimpleNamespace(species=hostile.key, level=hostile.level, group="g8")]
    calls = []

    def near(radius):
        calls.append(radius)
        return deer + pack + other

    got = None
    for i in range(60):
        for m in party.members:
            m.conditions.clear()
        r = camp(party, GameClock(22 * 60), danger=20, hostiles_near=near, rng=random.Random(i))
        if r.interrupted:
            got = r
            break
    assert got is not None and calls
    assert got.ambush.source == "nearby" and got.ambush.creatures == pack
    del wolves
    for i in range(60):                       # in a low-level cell only part of the pack finds the camp
        for m in party.members:
            m.conditions.clear()
        r = camp(party, GameClock(22 * 60), danger=0.5, hostiles_near=near, rng=random.Random(i))
        if r.interrupted:
            n = len(r.ambush.creatures)
            assert 1 <= n <= len(pack) and r.ambush.creatures == pack[:n]
            assert n == 1 or n * hostile.level <= 0.6 * len(party.members)
            break
    # only harmless animals around and no world to draw from: nobody attacks
    for i in range(30):
        assert not camp(party, GameClock(22 * 60), danger=20, hostiles_near=lambda r: deer,
                        rng=random.Random(i)).interrupted


def test_clock_listeners_run_every_hour_of_sleep(party):
    c, ticks = GameClock(), []
    c.subscribe(lambda clock, minutes: ticks.append(minutes))
    sleep(party, c, safe=True)
    assert ticks == [60] * 8


# ---------------------------------------------------------------- shops ----
def test_gold_helpers(party):
    assert total_gold(party) == 1200
    pay(party, 450, party.members[1])
    assert [m.gold for m in party.members] == [150, 0, 300, 300]
    with pytest.raises(ShopError):
        pay(party, 5000)
    assert pool_gold(party, party.members[2]) == 750 and total_gold(party) == 750
    assert share_gold(party) == 187 and [m.gold for m in party.members] == [189, 187, 187, 187]


def test_every_sellable_item_has_a_shop_in_a_city():
    kinds = {s.kind: s for s in services_for(None, place("city")).shops}
    assert set(kinds) == {"general", "weapons", "armor", "alchemist", "fletcher", "magic"}
    for it in ITEMS:
        if getattr(it, "cursed", False) or it.value <= 0:
            assert not any(s.carries(it) for s in kinds.values())
        elif it.kind == "trophy":                    # bought from hunters, never on the shelf
            assert not any(s.carries(it) for s in kinds.values())
            assert kinds[shop_kind_of(it)].offer(it) > 0 and kinds["general"].offer(it) > 0, it.key
        elif it.level > 20:                          # beyond any shop: found or made
            assert not any(s.carries(it) for s in kinds.values()) and kinds[shop_kind_of(it)].offer(it) > 0, it.key
        else:
            assert kinds[shop_kind_of(it)].carries(it), it.key


def test_shops_sell_healing_mana_and_ammunition_where_the_catalogue_has_them():
    city = services_for(None, place("city"))
    alchemist = {r["key"] for r in city.shop("alchemist").listing()}
    assert "heal_potion" in alchemist
    for key in ("mana_potion", "moderate_heal_potion"):
        if any(i.key == key for i in ITEMS):
            assert key in alchemist
    ammo = [i for i in ITEMS if i.kind == "ammo" and item_level(i) <= 4]
    fletcher = {r["key"]: r for r in city.shop("fletcher").listing()}
    village = {r["key"] for r in services_for(None, place("village")).shop("general").listing()}
    assert "heal_potion" in village                       # the basics are sold everywhere
    for it in ammo:
        assert it.key in fletcher and it.key in village
        assert fletcher[it.key]["pieces"] == bundle_of(it)


def test_village_shops_do_not_sell_top_gear():
    for rank, tier in (("village", 1), ("town", 2)):
        for shop in services_for(None, place(rank)).shops:
            assert all(r["level"] <= MAX_ITEM_LEVEL[tier] for r in shop.listing())
    v = services_for(None, place("village")).shop("general")
    c = services_for(None, place("city")).shop("general")
    assert v.price("dagger") > c.price("dagger")


def test_buy_and_sell(party):
    shop = services_for(None, place("town")).shop("weapons")
    brenna, sil = party.members[0], party.members[1]
    row = next(r for r in shop.listing(brenna) if r["key"] == "short_sword")
    stock, gold, purse = row["stock"], brenna.gold, shop.gold
    receipt = shop.buy(party, brenna, "short_sword")
    assert receipt.gold == row["price"] and brenna.gold == gold - row["price"]
    assert held(brenna, item("short_sword")) == 1 and shop.gold == purse + row["price"]
    assert next(r for r in shop.listing() if r["key"] == "short_sword")["stock"] == stock - 1
    offer = shop.offer("short_sword", brenna)
    assert 0 < offer < row["price"]
    back = shop.sell(party, brenna, "short_sword")
    assert back.gold == offer and held(brenna, item("short_sword")) == 0
    assert any(r["second_hand"] and r["key"] == "short_sword" for r in shop.listing())
    assert [r for r in shop.listing(sil) if r["key"] == "short_sword"][0]["usable"] is False
    with pytest.raises(ShopError):
        shop.sell(party, brenna, "short_sword")           # nothing left to sell
    with pytest.raises(ShopError):
        shop.sell(party, brenna, brenna.equipment["torso"])   # worn things are not for sale


def test_shop_limits_gold_stock_and_kind(party):
    town = services_for(None, place("town"))
    smith, alchemist = town.shop("weapons"), town.shop("alchemist")
    sil = party.members[1]
    for m in party.members:
        m.gold = 10
    with pytest.raises(ShopError, match="costs"):
        smith.buy(party, sil, "long_sword")
    party.members[0].gold = 5000
    with pytest.raises(ShopError):
        smith.buy(party, sil, "long_sword", pool=False)
    smith.buy(party, sil, "long_sword")                   # the party chips in
    assert sil.gold == 0 and party.members[0].gold < 5000
    n = next(r for r in alchemist.listing() if r["key"] == "heal_potion")["stock"]
    with pytest.raises(ShopError):
        alchemist.buy(party, sil, "heal_potion", count=n + 1)
    alchemist.buy(party, sil, "heal_potion", count=n)
    assert held(sil, item("heal_potion")) >= n
    assert alchemist.offer("long_sword") == 0
    with pytest.raises(ShopError, match="does not deal"):
        alchemist.sell(party, sil, "long_sword")
    alchemist.gold = 1
    with pytest.raises(ShopError, match="gold left"):
        alchemist.sell(party, sil, "heal_potion")
    with pytest.raises(ShopError):
        town.shop("magic")


def test_personality_moves_prices(party):
    shop = services_for(None, place("city")).shop("armor")
    a, b = party.members[0], party.members[1]
    a.attributes["per"], b.attributes["per"] = 18, 5
    assert shop.price("plate_mail", a) < shop.price("plate_mail") < shop.price("plate_mail", b)
    assert shop.offer("plate_mail", a) > shop.offer("plate_mail", b)


def test_shops_restock_with_the_clock(party):
    clock = GameClock()
    shop = services_for(None, place("city"), clock).shop("alchemist")
    party.members[0].gold = 100000
    n = next(r for r in shop.listing() if r["key"] == "heal_potion")["stock"]
    shop.buy(party, party.members[0], "heal_potion", count=n)
    assert not any(r["key"] == "heal_potion" and not r["second_hand"] for r in shop.listing())
    clock.advance(24 * 60)
    assert any(r["key"] == "heal_potion" and r["stock"] >= 4 for r in shop.listing())
    same = services_for(None, place("city"), GameClock()).shop("alchemist")
    again = services_for(None, place("city"), GameClock()).shop("alchemist")
    assert same.stock == again.stock and same.name == again.name      # same seed, same shop


# ---------------------------------------------------------- settlements ----
def test_settlement_tiers():
    assert [settlement_tier(place(r)) for r in ("city", "town", "village", "hamlet")] == [3, 2, 1, 0]
    ruin = place("city")
    ruin.ruined = 300
    assert settlement_tier(ruin) == 0
    old = SimpleNamespace(id=3, name="Old", kind="capital", ruined=None)       # no settlement stage: by kind
    assert settlement_tier(old) == 3
    assert settlement_tier(SimpleNamespace(id=4, name="Mine", kind="mine", rank="", ruined=None)) == 0
    none = services_for(None, place("hamlet"))
    assert none.inn is None and not none.shops


def test_services_by_size():
    village, town, city = (services_for(None, place(r)) for r in ("village", "town", "city"))
    assert [s.kind for s in village.shops] == ["general"] and village.inn.rooms == ("stable", "common")
    assert len(town.shops) == 4 and "room" in town.inn.rooms
    assert len(city.shops) == 6 and city.inn.rooms == CITY_ROOMS
    assert {r["service"] for r in city.listing()} >= {"inn", "shop_magic", "temple"}


def test_inn_stay_costs_gold_and_is_safe(party):
    inn = services_for(None, place("city")).inn
    hurt(party)
    party.members[0].add_condition(R.POISONED, R.PERMANENT)
    clock = GameClock(20 * 60)
    gold = total_gold(party)
    rows = {r["key"]: r for r in inn.listing(party)}
    assert rows["stable"]["price"] == 0 and rows["suite"]["price"] > rows["room"]["price"] > rows["common"]["price"]
    r = inn.stay(party, clock, "suite")
    assert r.safe and not r.interrupted and r.cost == rows["suite"]["price"] == gold - total_gold(party)
    assert (clock.day, clock.hour) == (2, 7)              # evening guests sleep until morning
    assert all(m.hp == m.max_hp for m in party.members) and not party.members[0].has(R.POISONED)
    assert ("Brenna", R.POISONED) in r.cured
    for m in party.members:
        m.gold = 0
    with pytest.raises(ShopError):
        inn.stay(party, clock, "room")
    assert inn.stay(party, clock, "stable").cost == 0     # the stables are free
    with pytest.raises(ShopError):
        services_for(None, place("village")).inn.stay(party, clock, "suite")


def test_service_book_keeps_shops_between_visits(world, party):
    clock = GameClock()
    book = ServiceBook(world, clock)
    site = next((s for s in world.sites if settlement_tier(s) >= 1), None)
    if site is None:
        pytest.skip("this world has no living settlement")
    town = book.at(site)
    assert book.at(site.id) is town and book.in_tile(site.x, site.y) is not None
    assert town.inn is not None and town.shops
    shop = town.shops[0]
    key = shop.listing()[0]["key"]
    party.members[0].gold = 10000
    shop.buy(party, party.members[0], key)
    saved = book.to_dict()
    fresh = ServiceBook(world, GameClock())
    fresh.load(saved)
    assert fresh.at(site).shop(shop.kind).stock == shop.stock
    assert fresh.clock.minutes == clock.minutes
    for ruin in (s for s in world.sites if s.ruined is not None):
        assert book.at(ruin).inn is None


def test_buildings_place_the_services(world, monkeypatch):
    """With the settlement stage the services stand in its buildings."""
    try:
        from worldgen import layout
    except ImportError:
        pytest.skip("settlement stage not merged yet")
    site = next((s for s in world.sites if settlement_tier(s) >= 1), None)
    if site is None:
        pytest.skip("this world has no living settlement")
    built = layout.service_buildings(world, site.id)
    town = ServiceBook(world).at(site)
    assert {"shop_" + s.kind for s in town.shops} == {r for r in built if r.startswith("shop_")}
    if "inn" in built:
        b = built["inn"]
        assert town.inn.position is not None and town.at(b.x, b.y) is town.inn


def test_camp_with_the_life_simulation(world, party):
    """The shared clock drives the simulation while the party sleeps, and its monsters do the ambushing."""
    try:
        from worldgen.sim import LifeSim
    except ImportError:
        pytest.skip("life simulation not merged yet")
    s = next(iter(world.sites))
    area = world.area_of_tile(s.x, s.y, 2, 2, level=6)
    sim = LifeSim(world)
    sim.activate(area.rx, area.ry, 2, 2, 6)
    clock = GameClock(22 * 60)
    ticks = []
    clock.subscribe(lambda c, m: ticks.append(len(sim.advance(m, night=c.is_night)) >= 0))
    n = world.config.region_tile_voxels
    position = (area.rx * n + n, area.ry * n + n)
    r = camp(party, clock, hours=3, danger=6, world=world, tile=(s.x, s.y), sim=sim, position=position,
             rng=random.Random(3))
    assert len(ticks) == r.hours
    if r.interrupted:
        assert r.encounter(party).monsters.standing


def test_ambush_size_follows_cell_level_and_party(world):
    """Start cell: a new party meets a few weak monsters, never a full war band."""
    from worldgen.data import fauna
    from worldgen.data.behavior import nature_of
    from worldgen.play.rest import pack_budget, wandering_pack
    assert pack_budget(1, 4) < pack_budget(1, 6) < pack_budget(3, 6)
    tiles = [(s.x, s.y) for s in world.sites][:6]
    for sleepers in (2, 4, 6):
        for i in range(60):
            pack = wandering_pack(world, tiles[i % len(tiles)], 1, True, random.Random(i), sleepers=sleepers)
            levels = [p.level for p in pack]
            assert not pack or len(pack) == 1 or sum(levels) <= pack_budget(1, sleepers)
            assert all(fauna.BY_KEY[p.species].level <= 2 for p in pack)
    met = [wandering_pack(world, tiles[i % len(tiles)], 6, True, random.Random(i), party_level=30) for i in range(120)]
    assert any(met) and [] in met                           # far below the party only hunters still come
    assert {nature_of(p[0].species) for p in met if p} == {"hunter"}
    big = max(len(wandering_pack(world, tiles[i % len(tiles)], 6, True, random.Random(i))) for i in range(60))
    small = max(len(wandering_pack(world, tiles[i % len(tiles)], 1, True, random.Random(i))) for i in range(60))
    assert small <= 3 and big >= small


def test_new_party_survives_a_night_in_the_start_cell(world):
    tiles = [(s.x, s.y) for s in world.sites][:4]
    specs = [("A", "dwarf", "fighter"), ("B", "elf", "mage"), ("C", "human", "priest"), ("D", "hobbit", "thief")]
    fights = wins = 0
    for i in range(60):
        p = create_party(specs, seed=i)
        r = camp(p, GameClock(21 * 60), world=world, tile=tiles[i % len(tiles)], danger=1, rng=random.Random(i))
        if r.ambush:
            fights += 1
            wins += r.encounter(p, seed=i).run().winner == "party"
    assert fights >= 5 and wins >= fights * 0.85


def test_new_party_can_afford_bed_and_supplies():
    p = create_party([("A", "dwarf", "fighter"), ("B", "elf", "mage"), ("C", "human", "priest"),
                      ("D", "hobbit", "thief")], seed=3)
    village = services_for(None, place("village"))
    gold = total_gold(p)
    week = 7 * village.inn.price("common", p)
    potion = village.shop("general").price("heal_potion")
    assert week + 2 * potion <= gold                   # a week of beds and two potions from the starting purse
    assert village.inn.price("common", p) <= 12        # about what one easy fight pays


def test_mana_returns_by_starting_class_outside_a_good_bed(party):
    """Wizardry VI/VII: spell points per hour and realm depend on the class a character started in."""
    from worldgen.play import mana_regen
    fighter, mage, priest = party.members[0], party.members[1], party.members[2]
    for m in party.members:
        m.attributes["vit"] = 10
    assert mana_regen(mage) == {"fire": 3, "water": 3, "air": 2, "earth": 2, "mental": 2, "divine": 3}
    assert mana_regen(priest)["air"] == 3 and set(mana_regen(fighter).values()) == {1}
    fighter.attributes["vit"] = 16
    assert set(mana_regen(fighter).values()) == {2}
    mage.past_classes = [("priest", 3)]                      # a priest who became a mage keeps a priest's rate
    assert mana_regen(mage)["air"] == 3
    mage.past_classes = []
    for realm in mage.sp:
        mage.sp[realm] = [0, 60]
    sleep(party, GameClock(), safe=True, quality=1.0)        # camp or common room: 8 hours at the hourly rate
    assert mage.sp["fire"][0] == 24 and mage.sp["air"][0] == 16
    for realm in mage.sp:
        mage.sp[realm] = [0, 60]
    sleep(party, GameClock(), safe=True, quality=4.0)        # private room: everything is back by morning
    assert all(cur == top for cur, top in mage.sp.values())


# ----------------------------------------------------- death and defeat ----
def test_temple_raises_the_dead_for_gold(party):
    from worldgen.play import Temple
    town, village = services_for(None, place("town"), GameClock()), services_for(None, place("village"))
    assert isinstance(town.temple, Temple) and services_for(None, place("city")).temple and village.temple is None
    assert any(r["service"] == "temple" for r in town.listing())
    pip = party.members[3]
    with pytest.raises(ShopError, match="alive"):
        town.temple.raise_dead(party, pip)
    prices = []
    for pip.level in (1, 3, 5, 6, 12):
        prices.append(town.temple.price(pip))
    assert prices == [40, 120, 200, 300, 900]
    ladder = []
    for pip.level in range(1, 51):
        ladder.append(town.temple.price(pip))
    assert ladder[-1] == 4700 and all(0 < b - a <= 100 for a, b in zip(ladder, ladder[1:]))      # no jump anywhere
    pip.level = 3
    pip.die()
    vit = pip.attributes["vit"]
    for m in party.members:
        m.gold = 40
    row = town.temple.listing(party)[0]
    assert (row["index"], row["price"], row["affordable"], row["charity"]) == (3, 120, True, False)
    r = town.temple.raise_dead(party, pip)
    assert pip.alive and pip.hp >= pip.max_hp // 2 and pip.attributes["vit"] == vit - 1
    assert r.gold == 120 == sum(r.shares.values()) and total_gold(party) == 40


def test_temple_helps_a_broke_party_every_few_days(party):
    clock = GameClock()
    temple = services_for(None, place("town"), clock).temple
    ol, pip = party.members[2], party.members[3]
    for m in party.members:
        m.gold = 1
    ol.die()
    pip.die()
    row = temple.listing(party)[0]
    assert row["charity"] and row["affordable"] and row["price"] == 4 and row["full_price"] == 40
    r = temple.raise_dead(party, ol)
    assert ol.alive and r.gold == 4 and total_gold(party) == 0 and "pity" in r.text
    row = temple.listing(party)[0]
    assert not row["charity"] and not row["affordable"] and row["price"] == 40
    clock.advance_hours(47)
    with pytest.raises(ShopError, match="in 2 days"):
        temple.raise_dead(party, pip)
    clock.alms_after = GameClock.from_dict(clock.to_dict()).alms_after        # survives saving
    clock.advance_hours(25)
    assert temple.raise_dead(party, pip).gold == 0 and pip.alive


def test_a_lost_fight_does_not_raise_those_who_were_dead_before(world, party):
    from worldgen.play import defeat
    from worldgen.rpg import encounter_from_creatures
    book = ServiceBook(world, GameClock())
    pip = party.members[3]
    pip.die()
    encounter_from_creatures(party, ["orc"], seed=1)
    for m in party.members:
        m.die()
    d = defeat(party, book, tile=(0, 0))
    assert d.still_dead == ["Pip"] and not pip.alive and len(d.raised) == 3
    assert all(m.alive for m in party.members[:3]) and any("Pip" in line for line in d.log)
    pip.revive(5)
    encounter_from_creatures(party, ["orc"], seed=2)
    for m in party.members:
        m.die()
    assert len(defeat(party, book, tile=(0, 0)).raised) == 4 and pip.alive


def test_purses_limit_what_a_day_of_selling_brings(party):
    from worldgen.play.shops import PURSE, PURSE_PER_DAY
    clock = GameClock()
    shop = services_for(None, place("city"), clock).shop("armor")
    a = party.members[0]
    a.attributes["per"] = 10
    dear = max((i for i in ITEMS if shop_kind_of(i) == "armor"), key=lambda i: i.value)
    plate = item("plate_mail")
    assert shop.offer(dear, a) <= PURSE[3] and shop.offer(plate, a) == plate.value // 2
    for _ in range(12):
        a.give(plate)
    sold = 0
    for day in range(4):
        while True:
            try:
                sold += shop.sell(party, a, "plate_mail").gold
            except ShopError:
                break
        clock.advance(24 * 60)
    assert PURSE[3] <= sold <= PURSE[3] + 3 * PURSE_PER_DAY[3]
    clock.advance(10 * 24 * 60)
    shop.refresh()
    assert shop.gold == PURSE[3]


def test_defeat_brings_the_party_to_the_last_settlement_for_half_its_gold(world, party):
    from worldgen.play import defeat
    homes = [s for s in world.sites if settlement_tier(s)]
    clock = GameClock(22 * 60)
    book = ServiceBook(world, clock)
    book.visit(homes[-1])
    party.members[0].add_condition(R.STONED, R.PERMANENT)
    for m in party.members[1:]:
        m.die()
    d = defeat(party, book, tile=(0, 0))
    assert d.services.settlement == homes[-1].id and d.tile == (homes[-1].x, homes[-1].y)
    assert d.gold_lost == 600 == total_gold(party) and len(d.raised) == 3
    assert all(m.alive and m.can_act and m.hp >= m.max_hp // 2 for m in party.members)
    assert clock.minutes == 30 * 60 and clock.is_quiet
    for i in range(20):                                       # the first camp after a defeat is left alone
        c = GameClock.from_dict(clock.to_dict())
        assert not camp(party, c, danger=20, world=world, tile=d.tile, rng=random.Random(i)).interrupted
    fresh = ServiceBook(world, GameClock())
    fresh.load(book.to_dict())
    assert fresh.last_visit == homes[-1].id and fresh.clock.quiet_until == clock.quiet_until
    lost = ServiceBook(world, GameClock())                     # never visited a town: the nearest one
    assert defeat(party, lost, tile=(homes[0].x, homes[0].y)).tile == (homes[0].x, homes[0].y)
    empty = ServiceBook(SimpleNamespace(sites=[], config=world.config), GameClock())
    d = defeat(party, empty, tile=(0, 0))
    assert d.services is None and d.tile is None


def test_a_beaten_new_party_recovers_without_gold(world, party):
    """Even broke and beaten three times over, a night or two in the free stables makes it fit again."""
    from worldgen.play import defeat
    clock = GameClock()
    book = ServiceBook(world, clock)
    book.visit(next(s for s in world.sites if settlement_tier(s)))
    for m in party.members:
        m.gold = 0
    for _ in range(3):
        for m in party.members:
            m.die()
        d = defeat(party, book)
        nights = 0
        while any(m.hp < m.max_hp for m in party.members):
            d.services.inn.stay(party, clock, "stable")
            nights += 1
        assert nights <= 2
    assert all(m.alive and m.can_act for m in party.members)


def test_at_most_one_ambush_per_night_and_about_even_odds_at_worst(world, party):
    tile = next((s.x, s.y) for s in world.sites)
    hit = 0
    for i in range(400):
        for m in party.members:
            m.conditions.clear()
        c = GameClock(21 * 60)
        r = camp(party, c, danger=20, world=world, tile=tile, rng=random.Random(i))
        if r.interrupted:
            hit += 1
            again = camp(party, c, hours=r.remaining_hours, danger=20, world=world, tile=tile, rng=random.Random(i))
            assert not again.interrupted and r.hours + again.hours == 8
    assert 120 < hit < 200                                    # at most 40 % of the nights


def test_shop_shows_what_the_party_can_afford_together(party):
    shop = services_for(None, place("town")).shop("weapons")
    sil = party.members[1]
    for m in party.members:
        m.gold = 60
    alone = {r["key"]: r for r in shop.listing(sil)}["long_sword"]
    pooled = {r["key"]: r for r in shop.listing(sil, party)}["long_sword"]
    assert 60 < pooled["price"] <= 240
    assert not alone["affordable"] and pooled["affordable"] and pooled["needs_pool"]
    r = shop.buy(party, sil, "long_sword")
    assert r.shares["Sil"] == 60 and sum(r.shares.values()) == r.gold and "Brenna" in r.text
    party.members[0].gold = 1000
    assert "chip" not in shop.buy(party, party.members[0], "cudgel").text


# --------------------------------------------------------------- trainers
def test_every_skill_has_a_grandmaster_trainer(world):
    from worldgen.play import settlement_tier, teachers_of, trainers
    from worldgen.rpg import SKILLS
    who = trainers(world)
    homes = [s for s in world.sites if settlement_tier(s) == 3] or [s for s in world.sites if settlement_tier(s)]
    for s in SKILLS:
        assert len(teachers_of(world, s.key)) >= min(2, len(homes)), s.key
    assert set(who) <= {s.id for s in world.sites if settlement_tier(s)}
    assert trainers(world) is who


def test_a_master_opens_the_tier_that_practice_cannot(world, party):
    from worldgen.play import trainers
    from worldgen.rpg.tiers import GRANDMASTER, MASTER
    book = ServiceBook(world)
    sid = next(s for s, skills in trainers(world).items() if "sword" in skills)
    school, hero = book.at(sid).school, party.members[0]
    hero.rise_to(12)
    hero.path = None                                            # the Blade path would pay less
    hero.skills["sword"], hero.tiers["sword"], hero.skill_points = 75, MASTER, 20
    assert hero.tier_obstacle("sword") == "needs a trainer"
    with pytest.raises(ValueError):
        hero.open_tier("sword")
    for m in party.members:
        m.gold = 0
    with pytest.raises(ShopError):
        school.teach(party, hero, "sword")
    party.members[1].gold = 1100
    receipt = school.teach(party, hero, "sword")
    assert receipt.gold == 1000 == 1100 - party.members[1].gold
    assert hero.skill_tier("sword") == GRANDMASTER and hero.skill_ceiling("sword") == 100 and hero.skill_points == 0
    with pytest.raises(ShopError):
        school.teach(party, hero, "sword")                  # the highest tier is open


# ------------------------------------------------------------- supplies ----
def test_a_full_rest_outside_uses_one_portion_per_living_member(party):
    assert supplies.outfit(party, 3) == 12
    party.members[3].hp = 0
    party.members[3].add_condition("dead", 9999)
    hurt(party)
    party.members[3].hp = 0
    r = camp(party, GameClock(), danger=0, rng=random.Random(1))
    assert (r.portions, r.fed) == (3, 1.0) and supplies.portions(party) == 9
    assert camp(party, GameClock(), 1, danger=0, rng=random.Random(1)).portions == 1       # a nap takes its share
    assert sleep(party, GameClock(), safe=True).portions == 0 and supplies.portions(party) == 8     # board is included


def test_supplied_camp_restores_what_it_always_did(party):
    supplies.outfit(party, 1)
    hurt(party)
    r = camp(party, GameClock(), danger=0, rng=random.Random(1))
    fed = [(m.hp, {k: v[0] for k, v in m.sp.items()}) for m in party.members]
    hurt(party)
    sleep(party, GameClock(), safe=True)
    assert r.fed == 1.0 and fed == [(m.hp, {k: v[0] for k, v in m.sp.items()}) for m in party.members]


def test_without_supplies_rest_stops_half_way_but_never_takes_anything(party):
    for m in party.members:
        m.max_hp = 40
    hurt(party)
    clock = GameClock()
    for _ in range(12):
        assert camp(party, clock, danger=0, rng=random.Random(1)).fed == 0
    for m in party.members:
        assert m.hp == 20 and m.stamina == m.max_stamina
        assert all(cur == -(-top // 4) for cur, top in m.sp.values())
        m.hp = 35
    camp(party, clock, danger=0, rng=random.Random(1))
    assert all(m.hp == 35 for m in party.members)
    hurt(party)
    supplies.stow(party, item("supplies"), 2)                 # half of what four need: half way between
    r = camp(party, clock, danger=0, rng=random.Random(1))
    assert r.fed == 0.5 and r.portions == 2 and supplies.portions(party) == 0


def test_hours_lost_to_an_ambush_stay_paid(party):
    near = lambda radius: [SimpleNamespace(species="giant_hare", level=2, awake=True)]
    for i in range(40):
        supplies.outfit(party, 1)
        clock = GameClock(22 * 60)
        r = camp(party, clock, danger=20, hostiles_near=near, rng=random.Random(i))
        if r.ambush and r.hours >= 2:
            break
        supplies.eat(party, 99)
    assert supplies.portions(party) == 0 and clock.fed_hours == r.remaining_hours
    again = camp(party, GameClock.from_dict(clock.to_dict()), r.remaining_hours, danger=20, hostiles_near=near)
    assert again.fed == 1.0 and again.portions == 0


def test_stores_sell_supplies_to_the_whole_party_until_the_packs_are_full(party):
    shop = Shop("t:general", "general", "Store", tier=1, seed=3)
    brenna = party.members[0]
    text = shop.buy(party, brenna, "supplies").text
    assert supplies.portions(party) == 6 and sum(m.count("supplies") > 0 for m in party.members) > 1 and "6 portions, 1 night" in text
    shop.stock["supplies"] = 99
    with pytest.raises(ShopError, match="full"):
        for _ in range(99):
            shop.buy(party, brenna, "supplies")
    assert all(m.load <= m.carrying_capacity for m in party.members) and 0 <= supplies.room(party) < 6


def test_food_from_the_land_costs_only_time(party):
    clock = GameClock()
    assert "1 portion" in supplies.forage(party, clock)
    assert supplies.portions(party) == 1 and clock.minutes == 8 * 60 + supplies.FORAGE_MINUTES
    supplies.stow(party, item("supplies"), 999)
    before = clock.minutes
    assert "full" in supplies.forage(party, clock) and clock.minutes == before


def test_supplies_cost_more_the_higher_the_level_of_the_party(party):
    shop = Shop("t:general", "general", "Store", tier=3, seed=3)
    brenna = party.members[0]
    first, sold = shop.price("supplies", brenna, party=party), shop.offer("supplies", brenna, 6)
    assert supplies.value(party) == 2 and first <= 13
    seen = [supplies.value(party)]
    for level in (5, 10, 20, 30, 50):
        for m in party.members:
            m.level = level
        seen.append(supplies.value(party))
    assert seen == [2, 11, 30, 120, 330, 1350]
    for m in party.members:
        m.level, m.gold = 10, 1000
    row = next(r for r in shop.listing(brenna, party) if r["key"] == "supplies")
    before = total_gold(party)
    assert shop.buy(party, brenna, "supplies").gold == row["price"] == before - total_gold(party) > 10 * first
    assert shop.offer("supplies", brenna, 6) == sold             # what the land gives for free is no gold mine
    assert shop.price("heal_potion", brenna, party=party) == shop.price("heal_potion", brenna)


def test_poison_wears_off_within_hours_and_then_wounds_close(party):
    a, b = party.members[1], party.members[3]                    # the dwarf is half immune
    for m in (a, b):
        m.max_hp = 40
    hurt(party)
    a.add_condition(R.POISONED, 40)                              # a trap: four hours
    clock = GameClock()
    r = sleep(party, clock, 3, safe=True)
    assert a.has(R.POISONED) and a.hp == 1 < b.hp
    r = sleep(party, clock, safe=True)
    assert not a.has(R.POISONED) and any("poison has left Sil" in line for line in r.log)
    seven = 1 + int((40 * .25 + a.attr("vit") / 3) / 8 * 7 + .999)
    assert a.hp == seven                                         # the first hour still belonged to the poison
    b.add_condition(R.POISONED, 2)
    assert fade_poison(party, 0, 5) == [] and fade_poison(party, 5, 13) == [b.name]     # minute by minute on foot, too


def test_the_market_of_the_half_peoples():
    from worldgen.data.relations import halves_of, quarter_name
    w = generate_world(WorldConfig.preset("smaller", seed=2))
    clock = GameClock()
    book, kinds = ServiceBook(w, clock), set()
    for s in w.sites:
        if not s.quarter:
            continue
        town = book.at(s)
        market = next(sh for sh in town.shops if sh.quarter)
        assert market.race in halves_of(s) and market.quarter == quarter_name(s) and market.position
        assert town.shop("general") is not market
        assert market.tier == (town.tier if s.quarter == "fair" else town.tier - 1)          # a poor quarter has poorer wares
        kinds.add(s.quarter)
    assert kinds == {"low", "fair"}
    market.gold, town.shop("general").gold = 7, 11
    again = ServiceBook(w, GameClock())
    again.load(book.to_dict())
    both = again.at(town.settlement)
    assert next(sh for sh in both.shops if sh.quarter).gold == 7 and both.shop("general").gold == 11
