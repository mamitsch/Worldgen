"""Items: ammunition and ranged combat, potions, magic and cursed gear, loot."""
import json
import random

import pytest

from worldgen.core import py_rng
from worldgen.play import GameClock, Piles, Shop, ShopError
from worldgen.rpg import (ITEM_BY_KEY, ITEMS, KINDS, SAMPLE_MONSTERS, Attack, Cast, Defend, Encounter, Equip,
                          MonsterTemplate, Party, UseItem, cast_outside_combat, create_character, create_party, hand_out, hand_over, items_of,
                          random_item, roll_loot, treasure_chest, use_item)
from worldgen.rpg import bags
from worldgen.rpg import rules as R
from worldgen.rpg.items import TROPHY_OF
from worldgen.rpg.spells import SPELL_BY_KEY

PARTY = [("Brenna", "dwarf", "fighter"), ("Kara", "human", "valkyrie", "female"), ("Robin", "elf", "ranger"),
         ("Sil", "elf", "mage"), ("Odo", "gnome", "priest"), ("Miu", "felpurr", "thief")]


def party_at(level=1, seed=1):
    party = create_party(PARTY, seed=seed)
    rng = py_rng("test", seed, level)
    for m in party:
        m.rise_to(level, rng)
    return party


def dummy(level=1, hp=1000, **kw):
    t = MonsterTemplate.derive("dummy", level, ("monster",), hp=f"{hp}", attacks=[dict(name="tap", damage="1")], **kw)
    return t.spawn(random.Random(1))


# ------------------------------------------------------------------ catalogue
def test_catalogue_is_consistent():
    assert len({i.key for i in ITEMS}) == len(ITEMS)
    for it in ITEMS:
        assert it.kind in KINDS, it.key
        assert it.value > 0 and 1 <= it.level <= (48 if it.kind in ("material", "potion", "bomb", "treasure") else 20), it.key
        if it.spell:
            assert it.spell in SPELL_BY_KEY, it.key
        if it.kind == "ammo":
            assert it.ammo and it.stackable and it.bundle > 1, it.key
        if it.kind == "weapon" and it.ammo:
            assert any(a.kind == "ammo" and a.ammo == it.ammo for a in ITEMS), it.key
    # a shop can filter: by kind, by level, without cursed goods
    village = items_of(("potion", "ammo"), max_level=3)
    assert {"heal_potion", "mana_potion", "arrow"} <= {i.key for i in village}
    assert not any(i.cursed for i in items_of())
    assert all(i.magical for i in items_of(magical=True)) and items_of(magical=True)
    # better things cost more and sit at a higher level
    plain, plus1, plus3 = (ITEM_BY_KEY[k] for k in ("long_sword", "long_sword_plus1", "long_sword_plus3"))
    assert plain.value < plus1.value < plus3.value and plain.level < plus1.level < plus3.level


# ----------------------------------------------------------------- ammunition
def test_a_bow_uses_up_arrows_and_falls_silent_without():
    party = party_at(1)
    robin = party.members[2]
    assert robin.equipment["weapon"].key == "short_bow" and robin.count("arrow") == 60
    assert robin.sheet()["ammo"]["count"] == 60
    party.move(robin, 5)                                         # to the back row
    robin.take("arrow", 58)
    target = dummy()
    fight = Encounter(party, [[target]], seed=3)
    orders = {m: Defend() for m in party}
    fight.round(orders | {robin: Attack(0)})
    fight.round(orders | {robin: Attack(0)})
    assert robin.count("arrow") == 0
    assert fight.options(robin)["attack_groups"] == []          # back row, bare hands
    ev = fight.round(orders | {robin: Attack(0)})
    assert any(e.kind == "no_ammo" for e in ev) and not any(e.kind == "hit" and e.actor is robin for e in ev)
    robin.give("arrow", 5)
    assert fight.options(robin)["attack_groups"] == [0]


def test_better_arrows_hit_harder_and_can_be_chosen():
    robin = create_character("Robin", "elf", "ranger", seed=1)
    plain = robin.attack_profiles()[0]
    robin.give("peacemaker", 10)
    assert robin.attack_profiles()[0].dice == plain.dice        # still shooting willow arrows
    robin.load_ammo("peacemaker")
    best = robin.attack_profiles()[0]
    assert best.dice.bonus == plain.dice.bonus + 4 and best.to_hit == plain.to_hit + 5 and best.uses == "peacemaker"
    robin.take("peacemaker", 10)
    assert robin.attack_profiles()[0].uses == "arrow"            # falls back to what is left
    with pytest.raises(ValueError):
        robin.load_ammo("quarrel")
    assert not ITEM_BY_KEY["quarrel"].usable_by(create_character("Sil", "elf", "mage", seed=1).cls)


def test_thrown_weapons_are_a_stack_that_runs_out():
    ninja = create_character("Kage", "human", "ninja", seed=2)
    assert ninja.count("shuriken") == 15 and ninja.equipment["weapon"] is None
    ninja.equip("shuriken")
    target = dummy()
    fight = Encounter([ninja], [[target]], seed=1)
    ninja.take("shuriken", 14)
    fight.round({ninja: Attack(0)})
    assert ninja.count("shuriken") == 0 and ninja.equipment["weapon"] is None
    assert ninja.attack_profiles()[0].name == "Hands & Feet"


def test_out_of_arrows_the_archer_draws_a_spare_weapon():
    party = party_at(1)
    robin = party.members[2]
    party.move(robin, 0)                                         # front row
    robin.take("arrow", 60)
    fight = Encounter(party, [[dummy()]], seed=1)
    assert "dagger" in fight.options(robin)["equip"]
    ev = fight.round()
    assert any(e.kind == "equip" and e.actor is robin for e in ev)
    assert robin.equipment["weapon"].key == "dagger" and ITEM_BY_KEY["short_bow"] in robin.inventory
    # by order: back to the bow once there are arrows again
    robin.give("arrow", 10)
    fight.round({robin: Equip("short_bow")})
    assert robin.equipment["weapon"].key == "short_bow"


def test_stacks_count_weight_and_trade():
    miu = create_character("Miu", "felpurr", "thief", seed=1)
    before = miu.load
    miu.give("arrow", 20)
    assert miu.count("arrow") == 20 and miu.load == pytest.approx(before + 2.0)
    assert ITEM_BY_KEY["arrow"] not in miu.inventory
    assert miu.take("arrow", 50) == 20 and miu.count("arrow") == 0
    miu.give("heal_potion", 3)
    assert miu.count("heal_potion") == 3
    assert miu.take("heal_potion", 2) == 2 and miu.count("heal_potion") == 1
    rows = {r["key"]: r for r in miu.sheet()["inventory"]}
    assert rows["throwing_knife"]["count"] == 8 and rows["heal_potion"]["value"] == 60


# ------------------------------------------------------- magic and the bow
def test_spells_and_ranged_combat_work_together():
    party = party_at(5)
    robin, sil = party.members[2], party.members[3]
    target = dummy(3)
    fight = Encounter(party, [[target]], seed=2)
    prof = robin.attack_profiles()[0]
    base = fight.to_hit_chance(robin, target, prof)
    target.add_condition("missile_shield", 5, 20)                # Missile Shield turns arrows aside
    assert fight.to_hit_chance(robin, target, prof) == base - 20
    target.cure("missile_shield")
    robin.add_condition(R.ENCHANTED, 5, 2)                       # Enchanted Blade helps the archer too
    assert fight.to_hit_chance(robin, target, prof) == min(97, base + 10)
    # one casts, one shoots, in the same round
    arrows = robin.count("arrow")
    spell = next(s for s in sil.castable() if s.hostile and s.kind == "damage")
    ev = fight.round({m: Defend() for m in party} | {robin: Attack(0), sil: Cast(spell, 1, 0)})
    assert robin.count("arrow") < arrows
    assert any(e.kind in ("cast", "fizzle", "backfire") and e.actor is sil for e in ev)


def test_poison_arrows_poison():
    robin = create_character("Robin", "elf", "ranger", seed=1)
    robin.give("poison_arrow", 30)
    robin.load_ammo("poison_arrow")
    target = dummy()
    fight = Encounter([robin], [[target]], seed=5)
    poisoned = False
    for _ in range(12):
        poisoned = poisoned or any(e.kind == "condition" and e.detail == R.POISONED for e in fight.round({robin: Attack(0)}))
    assert poisoned


# ------------------------------------------------------------------- potions
def test_healing_and_mana_potions_in_camp_and_in_battle():
    party = party_at(3)
    brenna, sil = party.members[0], party.members[3]
    brenna.hp = 1
    brenna.give("moderate_heal_potion")
    ev = use_item(brenna, "moderate_heal_potion")
    assert brenna.hp > 1 and brenna.count("moderate_heal_potion") == 0 and any(e.kind == "heal" for e in ev)
    for pool in sil.sp.values():
        pool[0] = 0
    assert not sil.castable()
    sil.give("mana_potion", 2)
    ev = use_item(sil, "mana_potion")
    assert any(e.kind == "mana" and e.amount > 0 for e in ev) and sil.castable() and sil.count("mana_potion") == 1
    assert all(pool[0] <= pool[1] for pool in sil.sp.values())
    # in battle, on someone else
    for pool in sil.sp.values():
        pool[0] = 0
    fight = Encounter(party, [[dummy()]], seed=1)
    assert any(u["key"] == "mana_potion" and u["target"] == "ally" for u in fight.options(sil)["use"])
    sil.take("mana_potion")
    brenna.give("mana_potion")
    fight.round({m: Defend() for m in party} | {brenna: UseItem("mana_potion", sil)})
    assert sil.castable() and brenna.count("mana_potion") == 0


def test_a_dry_mage_drinks_mana_on_autopilot():
    party = party_at(3)
    sil = party.members[3]
    for pool in sil.sp.values():
        pool[0] = 0
    sil.give("greater_mana_potion")
    fight = Encounter(party, [[dummy()]], seed=1)
    assert isinstance(fight.auto_action(sil), UseItem)


def test_wands_work_for_anyone_and_wear_out():
    brenna = create_character("Brenna", "dwarf", "fighter", seed=1)
    brenna.give("fire_stix")
    target = dummy()
    fight = Encounter([brenna], [[target]], seed=1)
    for _ in range(80):
        if not brenna.count("fire_stix"):
            break
        fight.round({brenna: UseItem("fire_stix", 0)})
    assert target.hp < target.max_hp
    assert brenna.count("fire_stix") == 0 and any(e.kind == "item_broke" for e in fight.events)


# ---------------------------------------------------------- magic and curses
def test_enchanted_gear_and_modifiers():
    brenna = create_character("Brenna", "dwarf", "fighter", seed=1)
    ac, prof = brenna.armor_class(), brenna.attack_profiles()[0]
    brenna.give("long_sword_plus2")
    brenna.equip("long_sword_plus2")
    better = brenna.attack_profiles()[0]
    assert better.to_hit == prof.to_hit + 10 and better.dice.bonus == prof.dice.bonus + 2
    brenna.give("ring_of_protection")
    brenna.equip("ring_of_protection")
    brenna.give("fire_opal")
    brenna.equip("fire_opal")                                   # second ring finger
    assert brenna.equipment["accessory"].key == "ring_of_protection"
    assert brenna.equipment["accessory2"].key == "fire_opal"
    assert brenna.armor_class() == ac - 1
    fire = brenna.resist("fire")
    brenna.unequip("accessory2")
    assert brenna.resist("fire") == fire - 35
    strength = brenna.attr("str")
    brenna.give("gauntlets_of_power")
    brenna.equip("gauntlets_of_power")
    assert brenna.attr("str") == strength + 2
    brenna.give("ring_of_regeneration")
    brenna.equip("ring_of_regeneration")
    brenna.hp = 1
    Encounter([brenna], [[dummy()]], seed=1).round({brenna: Defend()})
    assert brenna.hp >= 1                                        # one lost to the tap, one regained


def test_cursed_items_stick_until_the_curse_is_lifted():
    party = party_at(8)
    brenna, odo = party.members[0], party.members[4]
    brenna.give("blade_of_frenzy")
    brenna.equip("blade_of_frenzy")
    with pytest.raises(ValueError, match="cursed"):
        brenna.unequip("weapon")
    with pytest.raises(ValueError, match="cursed"):
        brenna.equip("long_sword")
    assert brenna.cursed_items and brenna.sheet()["equipment"]["weapon"] == "blade_of_frenzy"
    odo.learn_spell("remove_curse", force=True)
    odo.sp["divine"] = [40, 40]
    ev = cast_outside_combat(odo, SPELL_BY_KEY["remove_curse"], 1, target=brenna)
    assert any(e.kind == "curse_lifted" for e in ev)
    assert brenna.equipment["weapon"] is None and not brenna.cursed_items
    brenna.equip("long_sword")


# ---------------------------------------------------------------------- loot
def test_loot_follows_the_level_of_the_fallen():
    rng = random.Random(4)
    rats = SAMPLE_MONSTERS["giant_rat"].spawn_group(rng, 6)
    drop = roll_loot(rats, rng)                                  # animals carry no coins, only their skin
    assert drop.gold == 0 and all(it.kind == "trophy" or it.key == "hide" for it, _ in drop.items)
    assert not roll_loot(rats, rng, items=False)
    def haul(key, n=300):
        tpl = SAMPLE_MONSTERS[key]
        drops = [roll_loot(tpl.spawn_group(rng, 3), rng) for _ in range(n)]
        items = [it for d in drops for it, _ in d.items]
        return sum(d.gold for d in drops) / n, len(items) / n, sum(i.level for i in items) / max(1, len(items))
    low, high = haul("kobold_raider"), haul("greater_demon")
    assert 0 < low[0] < high[0] and 0.2 < low[1] < high[1] and low[2] + 3 < high[2]
    hoard = roll_loot([SAMPLE_MONSTERS["dragon"].spawn(rng)], rng)
    assert hoard.gold > 300 and sum(n for _, n in hoard.items) >= 4
    assert roll_loot([SAMPLE_MONSTERS["dragon"].spawn(rng)], rng, items=False).items == []


def test_random_items_and_chests():
    rng = random.Random(9)
    for level in (1, 5, 12, 20):
        for _ in range(200):
            it, n = random_item(level, rng)
            assert it.level <= level + 6 and n >= 1 and (n == 1 or it.stackable)
    assert all(random_item(3, rng, kinds=("potion",))[0].kind == "potion" for _ in range(50))
    assert not any(random_item(8, rng, cursed=False)[0].cursed for _ in range(300))
    chest = treasure_chest(6, rng)
    assert chest.gold > 0 and len(chest.items) >= 2 and chest.describe()


def test_the_party_picks_up_what_the_fallen_drop():
    found = []
    for seed in range(30):
        party = party_at(4, seed=seed)
        foes = SAMPLE_MONSTERS["kobold_raider"].spawn_group(py_rng("k", seed), 5)
        carried = sum(len(m.inventory) + sum(m.ammo.values()) for m in party)
        res = Encounter(party, [foes], seed=seed).run()
        if res.winner != "party":
            continue
        for it, n, who in res.loot:
            assert who in party.members and who.count(it.key) >= n
            found.append(it)
        assert any(e.kind == "loot" for e in res.events)
        if not res.loot:
            assert sum(len(m.inventory) + sum(m.ammo.values()) for m in party) <= carried
    assert found
    # gold only, for callers that hand out items themselves
    party = party_at(4)
    res = Encounter(party, [SAMPLE_MONSTERS["kobold_raider"].spawn_group(py_rng("k"), 5)], seed=1, loot=False).run()
    assert res.loot == []


# ------------------------------------------------------------------ trophies
def test_every_species_has_a_purse_or_a_trophy():
    from worldgen.data.fauna import FAUNA
    from worldgen.data.trophies import carries_purse
    from worldgen.play.shops import SHOP_KINDS
    for c in FAUNA:
        purse, trophy = carries_purse(c.key, (c.kind,)), TROPHY_OF.get(c.key)
        assert purse or trophy, c.key
        if purse and c.kind != "dragon":
            assert trophy is None, c.key
        if trophy:
            assert trophy.stackable and trophy.trade in SHOP_KINDS and trophy.level == c.level, c.key
            assert 5 * c.level <= trophy.value <= 20 * c.level, c.key
    assert "hare" not in {c.key for c in FAUNA if carries_purse(c.key, (c.kind,))}
    assert not carries_purse("giant_hare", ("giant",)) and carries_purse("frost_giant", ("monster",))
    assert not any(random_item(6, random.Random(s))[0].kind == "trophy" for s in range(300))


def test_hunting_feeds_a_new_party_but_does_not_make_it_rich():
    """Packs of beasts of level 1 to 3, sold at a village store: a day of four such fights pays the
    common room and more, but not a good weapon."""
    from worldgen.data.fauna import FAUNA
    from worldgen.play.services import ROOMS
    from worldgen.play.shops import Shop
    store = Shop("s:general", "general", "Goods", tier=1)
    rng = random.Random(3)
    beasts = [c for c in FAUNA if c.key in TROPHY_OF and not c.benign and c.level <= 3 and c.medium != "water"]
    pays = []
    for _ in range(600):
        c = rng.choice(beasts)
        pack = MonsterTemplate.from_creature(c).spawn_group(rng, rng.randint(c.group[0], min(c.group[1], 6)))
        drop = roll_loot(pack, rng)
        pays.append(sum(store.offer(it, None, n) for it, n in drop.items))
    day = 4 * sum(pays) / len(pays)
    assert day > 6 * ROOMS["common"].price + ITEM_BY_KEY["arrow"].bundle_value
    assert day < ITEM_BY_KEY["broadsword"].value


def test_shops_buy_trophies_and_do_not_put_them_on_the_shelf():
    from worldgen.play.shops import Shop, ShopError
    party = party_at(1)
    brenna, miu = party.members[0], party.members[5]
    brenna.give("wolf_trophy", 3)
    miu.give("giant_spider_trophy", 2)
    general, armourer = (Shop(f"s:{k}", k, k, tier=2, seed=1) for k in ("general", "armor"))
    assert not any(ITEM_BY_KEY[k].kind == "trophy" for k in general.stock)
    assert armourer.offer("wolf_trophy") > general.offer("wolf_trophy") > 0 == armourer.offer("giant_spider_trophy")
    gold = sum(m.gold for m in party)
    sold = armourer.sell_trophies(party)
    assert [r.pieces for r in sold] == [3] and brenna.count("wolf_trophy") == 0 and miu.count("giant_spider_trophy") == 2
    assert sum(m.gold for m in party) == gold + sold[0].gold and not armourer.second_hand
    with pytest.raises(ShopError):
        armourer.sell_trophies(party)
    # the purse of the shop is the limit
    general.gold = general.offer("giant_spider_trophy", miu) + 1
    assert [r.pieces for r in general.sell_trophies(party)] == [1] and miu.count("giant_spider_trophy") == 1


# ------------------------------------------------------------ packs and bags
def _hero():
    ch = create_character("Brenna", "human", "fighter", seed=3)
    ch.attributes["str"] = ch.attributes["vit"] = 18
    return ch


def test_a_pack_has_slots_and_small_things_share_them():
    ch = _hero()
    before = ch.space.used
    ch.give("heal_potion", 5)
    assert ch.space.used == before + 1                      # five potions, one slot
    ch.give("heal_potion")
    assert ch.space.used == before + 2
    ch.give("chain_hauberk")
    assert ch.space.used == before + 5                      # body armour is bulky
    ch.equip("chain_hauberk")
    assert ch.space.used == before + 5                      # the old cuirass has taken its place


def test_a_small_party_has_more_slots_each():
    assert [bags.pack_slots(n) for n in range(1, 7)] == [24, 24, 24, 18, 14, 12]
    party, crowd = Party([_hero()]), [_hero() for _ in range(5)]
    first = party.members[0]
    assert first.space.slots == 24
    herbs = first.room_for("supplies")
    first.give("heal_potion", 5 * 20)
    for n, m in enumerate(crowd, 2):
        party.add(m)
        assert {c.space.slots for c in party} == {bags.pack_slots(n)}
    assert party.pieces("heal_potion") == 100 and first.space.used > first.space.slots       # nothing is dropped ...
    assert first.room_for("dagger") == 0 < herbs                                          # ... but nothing more fits
    crowd[0].die()
    assert first.space.slots == 12                                                        # the fallen count
    for m in crowd:
        party.remove(m)
    assert first.space.slots == 24 and crowd[0].space.slots == 12


def test_room_ends_by_slots_or_by_weight():
    ch = _hero()
    free = ch.space.free
    assert ch.room_for("heal_potion") == free * 5
    ch.give("heal_potion", free * 5 - 2)
    assert ch.room_for("heal_potion") == 2 and ch.room_for("dagger") == 0
    weak = _hero()
    weak.attributes["str"] = weak.attributes["vit"] = 3
    n = weak.room_for("supplies")
    weak.give("supplies", n)
    assert weak.space.free > 0 and weak.load <= weak.carrying_capacity < weak.load + ITEM_BY_KEY["supplies"].weight


def test_a_spatial_bag_adds_slots_and_takes_the_weight():
    ch = _hero()
    slots, load = ch.space.slots, ch.load
    ch.give("supplies", 12)
    heavy = ch.load
    ch.give("small_spatial_bag")
    assert ch.space.slots == slots + ITEM_BY_KEY["small_spatial_bag"].slots
    assert heavy > load + 50 and ch.load <= load + 1.01     # only the bag itself is felt


def test_a_special_bag_holds_more_but_only_of_its_sort():
    plain, ore = ITEM_BY_KEY["small_spatial_bag"], ITEM_BY_KEY["small_ore_bag"]
    assert ore.value == plain.value and ore.slots > 2 * plain.slots
    ch = _hero()
    herbs, ores, swords = (ch.room_for(k) for k in ("healing_herb", "iron_ore", "dagger"))
    ch.give(ore)
    assert ch.room_for("iron_ore") > ores and ch.room_for("healing_herb") == herbs and ch.room_for("dagger") == swords
    used = ch.space.used
    ch.give("iron_ore", 20)
    assert ch.space.used == used and ch.space.special == (("ore", 4, ore.slots),)
    for key, sort in (("wolf_trophy", "part"), ("hide", "part"), ("gemstone", "ore"), ("mana_root", "herb"), ("wood", "")):
        assert bags.sort_of(ITEM_BY_KEY[key]) == sort


def test_nobody_uses_more_than_three_bags():
    ch = _hero()
    assert ch.room_for("small_herb_bag") == bags.BAGS_WORN
    ch.give("small_spatial_bag", 3)
    assert ch.room_for("vast_spatial_bag") == 0
    slots = ch.space.slots
    ch.give("small_spatial_bag")                            # forced on somebody, it is only luggage
    assert ch.space.slots == slots


def test_finds_go_to_who_has_room_and_the_rest_stays_behind():
    a, b = _hero(), _hero()
    a.give("dagger", a.space.free)
    shares = hand_out([a, b], ITEM_BY_KEY["iron_ore"], 3)
    assert shares == [(b, 3)]
    b.give("dagger", b.space.free)
    shares = hand_out([a, b], ITEM_BY_KEY["long_sword"], 2)
    assert shares == [(None, 2)] and a.left == {"long_sword": 2}
    b.give("small_ore_bag")
    assert hand_out([a, b], ITEM_BY_KEY["iron_ore"], 4)[0][0] is b


def test_what_lies_on_the_ground_can_be_fetched_for_a_day():
    clock, party = GameClock(), Party([_hero()])
    ch, piles = party.members[0], Piles(clock)
    ch.give("dagger", ch.space.free)
    hand_out(party.members, ITEM_BY_KEY["long_sword"])
    piles.collect(party, ("land", 1, 2))
    assert not ch.left and [(it.key, n) for it, n in piles.here(("land", 1, 2))] == [("long_sword", 1)]
    assert "full" in piles.take(party, ("land", 1, 2)) and not piles.here(("land", 1, 3))
    ch.take("dagger", 1)
    again = Piles(clock)
    again.load(json.loads(json.dumps(piles.to_dict())))
    assert "Brenna takes" in again.take(party, ("land", 1, 2)) and not again.here(("land", 1, 2))
    clock.advance(25 * 60)
    assert not piles.here(("land", 1, 2))


def test_shops_sell_bags_by_the_size_of_the_town_and_refuse_a_full_pack():
    village, city = (Shop("1:general", "general", "Goods", tier=t) for t in (1, 3))
    assert {k for k in village.stock if ITEM_BY_KEY[k].kind == "bag"} == {"small_spatial_bag", "small_herb_bag", "small_ore_bag", "small_trophy_bag"}
    assert "vast_spatial_bag" in city.stock
    party = Party([_hero()])
    ch = party.members[0]
    ch.gold = 1_000_000
    till = city.gold
    for _ in range(3):
        city.buy(party, ch, "small_spatial_bag")
    assert city.gold == till
    with pytest.raises(ShopError, match="3 bags"):
        city.buy(party, ch, "medium_spatial_bag")
    ch.give("dagger", ch.space.free)
    gold = ch.gold
    with pytest.raises(ShopError, match="no room"):
        city.buy(party, ch, "heal_potion")
    assert ch.gold == gold


def test_a_full_bag_is_not_given_away():
    a, b = _hero(), _hero()
    party = Party([a])
    a.give("small_ore_bag")
    a.give("iron_ore", 5 * (a.space.free + 3))
    with pytest.raises(ValueError, match="what is in it"):
        hand_over(a, ITEM_BY_KEY["small_ore_bag"], b)
    with pytest.raises(ShopError, match="what is in it"):
        Shop("1:general", "general", "Goods", tier=3).sell(party, a, "small_ore_bag")
    a.take("iron_ore", 40)
    assert hand_over(a, ITEM_BY_KEY["small_ore_bag"], b) == 1


def test_nobody_is_handed_more_than_fits():
    a, b = _hero(), _hero()
    a.give("heal_potion", 9)
    b.give("dagger", b.space.free - 1)
    assert hand_over(a, ITEM_BY_KEY["heal_potion"], b, 9) == 5 and a.count("heal_potion") == 4
    with pytest.raises(ValueError, match="no room"):
        hand_over(a, ITEM_BY_KEY["heal_potion"], b, 1)
