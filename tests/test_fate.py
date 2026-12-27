"""Characters rolled by fate: what is fixed, what is free, and the gifts."""
import os
import random
from collections import Counter

import pytest

from worldgen import rpg
from worldgen.rpg import fate as F
from worldgen.rpg import treasures as T
from worldgen.rpg.crafts import changed, salvage_of
from worldgen.rpg.lineage import ANCESTORS_MARK, PEOPLE


def rolls(n, seed=1):
    rng = random.Random(seed)
    return [rpg.roll_fate(rng) for _ in range(n)]


def first(test, seed=1):
    rng = random.Random(seed)
    return next(f for f in (rpg.roll_fate(rng) for _ in range(200_000)) if test(f))


def gifted(kind, people=None):
    return first(lambda f: f.gift and f.gift.kind == kind and (people is None or f.people == people))


def test_rolls_stay_in_range_and_match_the_people():
    found = rolls(4000)
    assert all(F.LEAST <= f.total <= F.MOST and all(5 <= v <= 15 for v in f.values) for f in found)
    assert 69 < sum(f.total for f in found) / len(found) < 73
    for f in found:
        p = PEOPLE[f.people]
        assert (f.blood is not None) == (p.blood == "any") and (f.element is None) == (not p.blood)
        assert (f.technique is not None) == (p.half or not p.blood)
        assert f.classes()
    assert {f.people for f in found} == set(PEOPLE) and {f.blood for f in found} >= {b.key for b in rpg.BLOODLINES}
    best, worst = max(found, key=lambda f: f.total), min(found, key=lambda f: f.total)
    assert worst.luck < 5 and best.luck > 95
    assert rolls(20) == rolls(20) and rolls(20) != rolls(20, seed=2)


def test_about_every_other_roll_has_a_gift_and_heart_blood_is_the_rarest():
    found = rolls(12_000)
    kinds = Counter(f.gift.kind for f in found if f.gift)
    assert 0.35 < sum(kinds.values()) / len(found) < 0.6
    humans = [f for f in found if f.people == "human"]
    assert 0 < sum(f.gift is not None and f.gift.kind == "blood" for f in humans) < 0.02 * len(humans)
    for f in found:
        if f.gift and f.gift.kind in ("weapon", "pearl") and PEOPLE[f.people].blood:        # never of a closed element
            assert f.gift.key.split("_")[-2] not in rpg.BLOOD_BY_KEY[f.blood or PEOPLE[f.people].blood].opposed


def test_arranging_opens_every_profession_that_the_values_allow():
    for f in rolls(150):
        for cls in rpg.CLASS_BY_KEY:
            order = f.arrange(cls)
            assert sorted(order.values()) == sorted(f.values)
            assert bool(f.missing(cls, order)) != f.allows(cls)
        assert f.advice() in f.classes()


def test_the_rolled_values_are_the_attributes():
    f = first(lambda f: f.people == "yao" and f.allows("samurai"))
    order = f.arrange("samurai")
    ch, beast = f.create("Ling", "samurai", order, seed=3)
    assert ch.attributes == dict(f.attributes(order), kar=f.karma)
    assert (ch.blood, ch.roots[0], ch.bonus_points) == (f.blood, f.element, 0)
    assert all(ch.attributes[a] == max(1, min(18, order[a] + f.change(a))) for a in F.ORDER)
    with pytest.raises(ValueError):
        f.create("Ling", "samurai", dict(order, str=15, spd=15, dex=15))
    weak = first(lambda f: not f.allows("ninja"))
    with pytest.raises(ValueError):
        weak.create("Ling", "ninja")


def test_treasures_grow_with_their_bearer():
    ch = rpg.create_character("Bo", "human", "fighter", seed=1)
    ch.give("fate_sword_fire_1")
    ch.equip("fate_sword_fire_1")
    ch.give("fate_ring_1")
    slots = ch.space.slots
    ups = ch.rise_to(16)
    assert ch.equipment["weapon"].key == "fate_sword_fire_3" and any(i.key == "fate_ring_3" for i in ch.inventory)
    assert ch.space.slots > slots and any("grows" in u.text() for u in ups)
    for sort in T.WEAPONS:
        shapes = [rpg.ITEM_BY_KEY[f"fate_{sort}_wind_{i}"] for i in range(1, len(T.GROWTH) + 1)]
        power = [i.damage.mean + i.bonus for i in shapes]
        assert power == sorted(power) and power[-1] > power[0] + 8 and all(i.fated and not i.value for i in shapes)
    for wrong in ("fate_sword_fire_0", "fate_sword_fire_8", "fate_sword_cheese_1", "fate_spoon_fire_1", "fate_ring_01", "fate_blood_cow", "fate_"):
        assert wrong not in rpg.ITEM_BY_KEY


def test_no_shop_loot_or_craft_touches_a_treasure():
    assert not any(i.fated for i in rpg.ITEMS)
    for key in ("fate_sword_fire_4", "fate_pearl_light_2", "fate_ring_1", "fate_blood_fox"):
        it = rpg.ITEM_BY_KEY[key]
        assert salvage_of(it) is None and all(changed(r, it) is None for r in rpg.RECIPES.values())


def test_a_pearl_gives_the_bonus_of_its_dao_once_more():
    ch = rpg.create_character("Bo", "human", "fighter", seed=1)
    ch.rise_to(4)
    ch.element = "fire"
    plain = ch.dao_mod("str")
    ch.give("fate_pearl_fire_1")
    ch.equip("fate_pearl_fire_1")
    assert ch.dao_mod("str") == 2 * plain > 0
    ch.element = "metal"
    assert ch.dao_mod("str") == plain


def test_gifts_of_the_blood():
    f = gifted("blood", "half_yao")
    ch, _ = f.create("Ling", f.advice())
    assert ch.blood_stage == 1 and ch.strong_root == f.element
    f = gifted("blood", "yao")
    ch, _ = f.create("Ling", f.advice())
    assert ANCESTORS_MARK in ch.insights and not ch.seeks_ancestor
    ch.rise_to(20)
    if ch.blood_stage == 1:
        ch.skill_points = 50
        ch.train_body()                             # without a single essence
    assert ch.blood_stage == 2
    f = gifted("blood", "human")
    ch, _ = f.create("Ling", f.advice())
    assert ch.blood is None and ch.count(f.gift.key) == 1
    with pytest.raises(ValueError):
        ch.take_in_blood(f.gift.key.rsplit("_", 1)[1])          # the rule for humans stands


def test_gifts_are_in_hand_or_in_the_pack():
    for f in [f for f in rolls(600) if f.gift and f.gift.key.startswith("fate_")]:
        for cls in f.classes():
            ch, _ = f.create("Ling", cls)
            it = rpg.ITEM_BY_KEY[f.gift.key]
            assert it in ch.inventory or it in ch.equipment.values()
            if it.ammo and it in ch.equipment.values():
                assert ch.shots_left() > 0


# ------------------------------------------------------------ the screen ----
def test_choices_of_the_screen():
    from gameui.creation import Creation

    c = Creation(1, fate_seed=5)
    c.set_race("elf")
    before = (c.race, c.cls, c.bonus)
    c.by_fate(True)
    one = c.fate.fate
    c.by_fate(False)
    assert (c.race, c.cls, c.bonus) == before
    c.by_fate(True)
    assert c.fate.fate is one                       # looking at the other screen loses nothing
    c.keep()
    c.reroll()
    assert c.fate.fate is not one
    c.leaf(-1)
    assert c.fate.fate is one and c.race == one.people
    c.leaf(1)
    c.recall()
    assert c.fate.fate is one
    a, b = list(c.fate.order)[:2]
    was = dict(c.fate.order)
    c.swap(a)
    c.swap(b)
    assert (c.fate.order[a], c.fate.order[b]) == (was[b], was[a])
    c.set_class(one.advice())
    c.type_name("Mei")
    c.reroll()
    assert c.name == "Mei"                          # a name given by hand stays
    c.recall()
    made = c.create()
    assert made.name == "Mei" and not c.fate.kept and all(r[0] is not one for r in c.fate.rolls)
    # a wish is remembered until a roll allows it
    c.set_class("valkyrie")
    for _ in range(200):
        c.reroll()
        assert (c.fate.cls == "valkyrie") == c.fate.fate.allows("valkyrie")
    # without a seed no two visits are alike
    assert _values(Creation(1)) != _values(Creation(1))


def _values(c):
    c.by_fate(True)
    return [c.fate.fate.values, c.fate.fate.karma, c.fate.fate.people, c.reroll(), c.fate.fate.values]


def test_a_spirit_beast_comes_and_goes_with_its_hero():
    from gameui.creation import Creation

    c = Creation(1, fate_seed=5)
    c.by_fate(True)

    def next_with_beast():
        while not (c.fate.fate.gift and c.fate.fate.gift.kind == "beast"):
            c.reroll()
        return c.fate.fate.gift
    gift = next_with_beast()
    made = c.create()
    assert [m.is_beast for m in c.members] == [False, True] and c.members[0] is made
    beast = c.members[1]
    assert beast.blood == gift.key and beast.level == 1 and beast.master == made.name
    c.dismiss(1)
    assert not c.members                            # sent away together
    c.by_fate(False)
    for _ in range(5):
        c.create()
    c.by_fate(True)
    next_with_beast()
    assert c.create() is None and len(c.members) == 5 and "place of its own" in c.message


def test_the_screen_draws_and_the_treasures_are_saved(tmp_path, monkeypatch):
    pygame = pytest.importorskip("pygame")
    monkeypatch.setenv("WORLDGEN_SAVES", str(tmp_path))
    os.environ["SDL_VIDEODRIVER"] = "dummy"
    from gameui import save
    from gameui.app import App
    from gameui.creation import Creation
    from gameui.game import Game
    from worldgen import WorldConfig, generate_world

    world = generate_world(WorldConfig.preset("pocket", seed=7))
    game = Game(world, create=True, start_tile=world.starts[0])
    game.creation = c = Creation(7, fate_seed=3)
    app = App(game, (1280, 800))

    def press(key):
        app.handle(pygame.event.Event(pygame.KEYDOWN, key=key, unicode="", mod=0))
    try:
        press(pygame.K_F1)
        assert c.fate is not None
        kinds = set()
        for _ in range(3000):
            press(pygame.K_F2)
            gift = c.fate.fate.gift
            if gift and gift.kind not in kinds:
                kinds.add(gift.kind)
                app.draw()
                press(pygame.K_UP)
                app.draw()
                press(pygame.K_RETURN)
                app.draw()
            if len(kinds) == len(F.GIFTS):
                break
        assert len(c.members) == 6 and sum(m.is_beast for m in c.members) == 1
        press(pygame.K_F5)
        app.draw()
        keys = [[i.key for i in m.inventory] for m in game.rpg.members]
        again = save.load(save.save(game), world)
        assert [[i.key for i in m.inventory] for m in again.rpg.members] == keys
    finally:
        pygame.quit()
