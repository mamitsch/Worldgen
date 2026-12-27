"""Light that is carried, burns down and is smothered (worldgen.play.light)."""
import random

import pytest

from worldgen.dungeon import Delve, generate_dungeon
from worldgen.play import GameClock, light
from worldgen.play.shops import Shop
from worldgen.rpg import Encounter, MonsterTemplate, Party, create_character
from worldgen.rpg.items import ITEM_BY_KEY


def party(race="human", torches=3, **more):
    p = Party([create_character("Ling", race, "fighter", seed=1)])
    light.outfit(p, torches)
    for key, n in more.items():
        p.members[0].give(key, n)
    return p


def smothered_dungeon():
    return next((d, k) for d in (generate_dungeon(s, 20, 3) for s in range(40)) for k in (2, 3) if d.smothers(k))


def test_torches_burn_down_one_after_the_other():
    p = party()
    assert p.lit and (p.lamp, p.fuel, light.have(p, "torch")) == ("torch", 60, 2)
    assert light.burn(p, 59) == [] and p.fuel == 1
    assert "1 torch left" in light.burn(p, 5)[0] and p.fuel == 56
    assert "None left" in light.burn(p, 60)[0] and p.fuel == 56
    assert light.burn(p, 52) == ["The last torch flickers."]
    assert "It is dark" in light.burn(p, 10)[0] and not p.lit and light.burn(p, 60) == [] and not light.kindle(p)
    p = party()
    light.burn(p, 130)                                           # a long time takes several
    assert p.fuel == 50 and light.have(p, "torch") == 0
    p.lit = False
    light.burn(p, 500)
    assert p.fuel == 50                                          # put out, it keeps


def test_magic_light_never_goes_out_and_takes_over():
    p = party(torches=1, glowstone=1)
    assert "glowstone has to do" in light.burn(p, 60)[0] and p.lit and p.lamp == "glowstone"
    assert light.burn(p, 10_000) == [] and light.reach(p) == 3
    p.members[0].give("magic_lantern")
    assert light.kindle(p) and p.lamp == "magic_lantern" and light.reach(p) == 6
    p.members[0].give("torch", 1)
    assert light.kindle(p, None, smothered=True) and p.lamp == "torch"         # fire is best where magic is smothered
    light.kindle(p, "magic_lantern")
    p.members[0].take("magic_lantern", 1)
    light.burn(p, 1)
    assert p.lit and p.lamp == "glowstone"                       # what was sold does not shine


def test_an_uncounted_light_never_ends():
    p = Party([create_character("Ling", "human", "fighter", seed=1)])
    assert light.burn(p, 10_000) == [] and p.lit and light.reach(p, smothered=True) == 4


def test_some_deep_floors_smother_magic_light():
    floors = [d.smothers(k) for d in (generate_dungeon(s, 20, 3) for s in range(60)) for k in (2, 3)]
    assert 0.12 < sum(floors) / len(floors) < 0.40
    assert not any(generate_dungeon(s, 1, 3).smothers(k) for s in range(20) for k in (1, 2, 3))
    d, depth = smothered_dungeon()
    seen = {}
    for lamp in ("torch", "glowstone", "magic_lantern"):
        p = party(glowstone=1, magic_lantern=1)
        light.kindle(p, lamp)
        delve = Delve(d, p, clock=GameClock(), seed=1)
        notes = delve.enter(depth)
        assert any(n.kind == "smothered" for n in notes) and delve.view()["smothered"]
        seen[lamp] = delve.view()["reach"], len(delve.here.seen)
    assert seen["torch"][0] == 4 and seen["glowstone"] == seen["magic_lantern"] and seen["glowstone"][0] == 2
    assert seen["glowstone"][1] < seen["torch"][1]


def test_a_smothered_light_is_like_the_moon_in_a_fight():
    foe = MonsterTemplate.derive("dummy", 3, ("animal",), hp="50")
    gloom = lambda p, **kw: Encounter(p, [[foe.spawn(random.Random(1))]], seed=1, **kw).gloom      # noqa: E731
    p = party()
    assert gloom(p, dark=2) == 0 and gloom(p, dark=2, faint=True) == 1 and gloom(p, dark=0, faint=True) == 0
    p.lit = False
    assert gloom(p, dark=2) == 2


def test_a_delve_burns_torches_and_goes_dark():
    d = generate_dungeon(3, 1, 3)
    p = party(torches=1)
    delve = Delve(d, p, clock=GameClock(), seed=1)
    delve.enter()
    p.fuel = 12
    notes = delve.search() + delve.glow()
    assert any("flickers" in n.text for n in notes)
    delve.search()
    assert any("dark" in n.text for n in delve.glow()) and not p.lit and delve.view()["reach"] == 1


@pytest.mark.parametrize("kind,key", [("general", "torch"), ("general", "glowstone"), ("magic", "magic_lantern")])
def test_shops_sell_light(kind, key):
    shop = Shop("s", kind, "Shop", 3, 1, clock=GameClock())
    p = party(torches=0)
    p.members[0].gold = 100_000
    assert shop.stock[key] > 0
    receipt = shop.buy(p, p.members[0], key)
    assert light.have(p, key) == ITEM_BY_KEY[key].bundle and (key != "torch" or "6 torches" in receipt.text)
