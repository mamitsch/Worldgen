"""Spirit beasts: companions in the place of a party member."""
import os
import random

import pytest

from gameui import combat, save
from gameui.game import Game
from worldgen import WorldConfig, generate_world, rpg
from worldgen.data import fauna
from worldgen.model import Creature
from worldgen.play import share_gold
from worldgen.play.shops import hand_gold
from worldgen.rpg.beasts import AGES, HIDE, _at

KINDS = [k.key for k in rpg.SPIRIT_BEASTS]


@pytest.fixture(scope="module")
def world():
    return generate_world(WorldConfig.preset("pocket", seed=7))


@pytest.fixture()
def game(world, tmp_path, monkeypatch):
    monkeypatch.setenv("WORLDGEN_SAVES", str(tmp_path / "saves"))
    return Game(world)


def _pair(kind="wolf", level=1):
    hero = rpg.create_character("Ling", "human", "fighter", seed=1)
    hero.rise_to(level)
    return hero, rpg.spirit_beast(kind, owner=hero, seed=3, level=level)


def _tame_fight(party, species="wolf", hp=0.1, seed=1, level=None):
    foe = rpg.MonsterTemplate.from_creature(fauna.BY_KEY[species], **({"level": level} if level else {})).spawn(random.Random(seed))
    foe.hp = max(1, int(foe.max_hp * hp))
    return rpg.Encounter(party, [[foe]], seed=seed), foe


def _until_tamed(party, hero, **kw):
    for seed in range(40):
        enc, foe = _tame_fight(party, seed=seed, **kw)
        enc.round({m: rpg.Tame(foe) if m is hero else rpg.Defend() for m in party})
        if enc.tamed:
            return enc, foe
        for m in party:
            m.rest()
    raise AssertionError("never tamed")


# ---------------------------------------------------------------- rules ----
def test_the_kinds_are_the_bloodlines_and_know_real_spells_and_animals():
    assert sorted(KINDS) == sorted(b.key for b in rpg.BLOODLINES)
    for k in rpg.SPIRIT_BEASTS:
        assert k.weight > 0 and k.text and k.element
        assert all(s in fauna.BY_KEY for s in k.species) and k.species
        assert all(s in rpg.SPELL_BY_KEY for s, _ in k.spells)


@pytest.mark.parametrize("kind", KINDS)
def test_a_beast_grows_by_itself(kind):
    _, b = _pair(kind)
    assert b.level == 1 and b.is_beast and b.master == "Ling" and b.age == AGES[0]
    b.gain_xp(b.cls.xp_for_level(41), auto=False)              # the game asks heroes, never a beast
    assert b.level == 41 and b.age == "ancient" and b.blood_stage == 3
    assert not (b.skill_points or b.spell_picks or b.can_level_up or b.body_options() or b.element_options())
    assert {s for s, lv in b.kind.spells if lv <= 41} == b.spells
    assert len(b.new_levels) == 40 and any("ancient" in up.text() for up in b.new_levels)
    sheet = b.sheet()
    assert sheet["race_name"] == b.kind.name and not sheet["skills"] and sheet["blood"]["key"] == kind
    assert b.max_hp > 100 and b.armor_class() < -25


def test_curves_are_straight_between_their_points():
    assert _at(HIDE, 1) == HIDE[0][1] and _at(HIDE, 50) == _at(HIDE, 60) == HIDE[-1][1]
    assert [_at(HIDE, lv) for lv in range(1, 51)] == sorted(_at(HIDE, lv) for lv in range(1, 51))


def test_a_beast_has_no_hands_pack_or_purse():
    hero, b = _pair()
    party = rpg.Party([b, hero])
    with pytest.raises(ValueError):
        b.equip("long_sword")
    assert not b.room_for("long_sword") and hero.party_of == 1            # the hero packs for one
    got = rpg.hand_out(party.members, rpg.ITEM_BY_KEY["heal_potion"], 2)
    assert got == [(hero, 2)]
    before = hero.gold
    hand_gold(party, 11)
    assert (hero.gold, b.gold) == (before + 11, 0)
    share_gold(party)
    assert b.gold == 0
    assert rpg.best_crafter(party, "mining") is hero
    b2 = rpg.spirit_beast("ape")
    assert rpg.heroes([b, b2]) == [b, b2]                           # if nobody else is left, they must do


def test_a_beast_fights_on_its_own_and_takes_its_share():
    hero, b = _pair("tiger", 6)
    other = rpg.create_character("Bo", "human", "fighter", seed=5)
    third = rpg.create_character("Mei", "human", "fighter", seed=6)
    party = rpg.Party([hero, other, third, b])                             # in the second row it still reaches
    enc, foe = _tame_fight(party, "wolf", 1.0)
    assert enc.options(b)["attack_groups"] == [0] and enc.options(b)["tame"] == []
    xp = b.xp
    assert enc.run().winner == "party" and b.xp > xp


# -------------------------------------------------------- arts and the core ----
def test_points_come_with_levels_and_depths_with_age():
    b = rpg.spirit_beast("tiger", level=1)
    assert b.art_points == 1 and "deep_spring" not in {a.key for a in b.art_choices}
    b.learn_art("iron_hide")
    assert b.art_points == 0 and "level 4" in b.art_obstacle("great_heart") and b.body_mod("physical") == 4
    b = rpg.spirit_beast("tiger", level=19)                          # a late one has as many points as one raised
    assert b.art_points == 5
    b.learn_art("iron_hide")
    assert "grown, level 20" in b.art_obstacle("iron_hide")
    with pytest.raises(ValueError):
        b.learn_art("iron_hide")
    b.gain_xp(b.cls.xp_for_level(40))
    b.learn_art("iron_hide")
    b.learn_art("iron_hide")
    assert b.arts["iron_hide"] == 3 and b.art_obstacle("iron_hide") == "fully learned" and b.body_mod("physical") == 12


@pytest.mark.parametrize("kind", KINDS)
def test_every_art_does_something(kind):
    def numbers(b):
        rng = random.Random(1)
        spell = rpg.SPELL_BY_KEY["heal_wounds"]
        return (b.max_hp, b.armor_class(), b.resist("mental"), b.initiative(rng), b.body_mod("physical"), b.dao_strike, b.spell_mods(spell).get("heal"),
                sum(p[1] for p in b.sp.values()), b.attack_profiles()[0].dice)
    for art in rpg.spirit_beast(kind).art_choices:
        b = rpg.spirit_beast(kind, level=40)
        for depth in (1, 2, 3):
            before = numbers(b)
            assert b.learn_art(art.key) == b.art_words(art.key, depth)
            assert numbers(b) != before, (art.key, depth)
    b = rpg.spirit_beast(kind, level=50)
    names = b.follow_instinct()
    assert len(names) == 13 and not b.art_points and not b.open_arts


def test_essence_refines_the_core():
    hero, b = _pair("crane", 24)
    party = rpg.Party([hero, b])
    assert b.meal(party) == 0 and "Hungry" in b.hunger
    hero.give("bright_dust", rpg.CORE_PIECES)
    hero.give("runic_essence", rpg.CORE_PIECES)                      # too much for it yet
    was = b.max_hp, b.armor_class(), b.spell_mods(rpg.SPELL_BY_KEY["make_wounds"])["damage"]
    assert b.meal(party) == 2 and b.feed(party) == 2
    now = b.max_hp, b.armor_class(), b.spell_mods(rpg.SPELL_BY_KEY["make_wounds"])["damage"]
    assert now[0] > was[0] and now[1] == was[1] - 2 and now[2] > was[2]
    assert hero.count("bright_dust") == 0 and hero.count("runic_essence") == rpg.CORE_PIECES
    with pytest.raises(ValueError):
        b.feed(party)
    b.gain_xp(b.cls.xp_for_level(30))
    assert b.meal(party) == 4


def test_the_touch_leaves_the_wound_of_the_element():
    hero, b = _pair("tiger", 40)
    for _ in range(3):
        b.learn_art("elemental_touch")
    party = rpg.Party([hero, b])
    seen = set()
    for seed in range(12):
        enc, foe = _tame_fight(party, "giant_rat", 1.0, seed, level=40)
        foe.hp = foe.max_hp = 5000
        for _ in range(5):
            enc.round({b: rpg.Attack(0), hero: rpg.Defend()})
            seen |= set(foe.conditions)
    assert b.wound in seen


# --------------------------------------------------------------- taming ----
def test_only_worn_wild_beasts_can_be_tamed():
    hero, b = _pair(level=5)
    party = rpg.Party([hero])
    enc, foe = _tame_fight(party, hp=1.0)
    assert rpg.taming_chance(hero, foe) == 0 and enc.options(hero)["tame"] == []
    foe.hp = foe.max_hp // 3
    weak = rpg.taming_chance(hero, foe)
    foe.hp = 1
    assert 0 < weak < rpg.taming_chance(hero, foe) and enc.options(hero)["tame"] == [0]
    assert rpg.taming_chance(b, foe) == 0
    foe.summoned = True
    assert rpg.taming_chance(hero, foe) == 0
    _, goblin = _tame_fight(party, "giant_rat")
    assert rpg.tame_kind(goblin) is None


def test_kindred_blood_helps():
    chances = []
    for blood in ("wolf", "crow"):
        ch = rpg.create_character("Ling", f"yao:{blood}", "fighter", seed=1)
        ch.attributes.update(per=10, kar=10)
        chances.append(rpg.taming_chance(ch, _tame_fight(rpg.Party([ch]), hp=0.3)[1]))
    assert chances[0] == chances[1] + 20


def test_a_tamed_beast_joins_and_counts_as_beaten():
    hero, _ = _pair(level=2)
    party = rpg.Party([hero])
    enc, foe = _until_tamed(party, hero)
    r = enc.result
    assert r.winner == "party" and r.xp == foe.xp and r.shares[hero.uid] > 0 and not r.loot
    assert party.members[1:] == r.tamed and r.tamed[0].kind.key == "wolf"
    assert r.tamed[0].level == min(hero.level, foe.level) and r.tamed[0].master == "Ling"


def test_a_full_party_takes_beasts_into_the_pouch_until_that_is_full():
    party = rpg.create_party([(f"M{i}", "human", "fighter") for i in range(6)])
    hero = party.members[0]
    for n in range(rpg.POUCH_BEASTS):
        _until_tamed(party, hero)
        assert len(party.pouch) == n + 1 and len(party) == 6
    enc, foe = _tame_fight(party)
    assert party.beast_room == 0 and enc.options(hero)["tame"] == []
    assert not party.welcome(rpg.spirit_beast("fox"))


# --------------------------------------------------------- changing places ----
def test_places_are_changed_at_the_pouch_and_the_inn():
    hero, wolf = _pair()
    party, fox = rpg.Party([hero]), rpg.spirit_beast("fox")
    assert party.welcome(wolf) and wolf in party.members
    party.pouch.append(fox)
    party.call(fox, wolf)
    assert party.members == [hero, fox] and party.pouch == [wolf]
    party.call(wolf)
    party.send_to_rest(fox)
    assert party.members == [hero, wolf] and party.pouch == [fox]
    with pytest.raises(ValueError):
        party.send_to_rest(hero)
    with pytest.raises(ValueError):
        party.leave_behind(hero)                             # beasts do not lead
    friend = rpg.create_character("Bo", "human", "mage", seed=2)
    party.add(friend)
    assert hero.party_of == 2
    party.leave_behind(friend)
    assert party.waiting == [friend] and hero.party_of == 1
    party.fetch(friend)
    assert not party.waiting and friend in party.members
    party.set_free(fox)
    party.set_free(wolf)
    assert party.members == [hero, friend] and not party.pouch


def test_a_night_closes_the_wounds_of_those_who_rest(game):
    from worldgen.play import sleep
    fox = rpg.spirit_beast("fox")
    fox.hp = 1
    game.rpg.pouch.append(fox)
    sleep(game.rpg, game.clock, safe=True)
    assert fox.hp > 1


# ----------------------------------------------------------------- the game ----
def _wolves(n=1):
    return [Creature("wolf", "animal", 3, 10 + k, 20, 170, 0, "pack") for k in range(n)]


def _tame_in(game, tries=60):
    """Wound a wolf and tame it by the orders of the screen."""
    for _ in range(tries):
        game.battle = None
        for m in game.rpg.members:
            m.rest()
            m.hp = m.max_hp
        game.fight(_wolves())
        b = game.battle
        foe = b.enc.monsters.actors[0]
        foe.max_hp, foe.hp = 100, 1
        while b.state == combat.ONGOING and b.round < 1:
            game.battle_events(b.choose(combat.TAME if combat.TAME in b.verbs() else combat.PARRY))
        if b.enc.tamed:
            return b
    raise AssertionError("never tamed")


def test_taming_in_the_game(game):
    b = _tame_in(game)
    assert b.state == combat.WON and len(b.slain()) == 1 and not b.survivors()
    assert any(line.startswith("Tamed: ") for line in b.spoils())
    assert len(game.rpg.pouch) == 1 and game.has_beasts
    game.end_battle()
    beast, old = game.rpg.pouch[0], game.rpg.pouch[0].name
    assert not game.let_out(beast) and "at most" in game.log[-1]
    assert game.rename_beast(beast) and old in game.log[-1]
    game.rpg.remove(game.rpg.members[5])
    assert game.let_out(beast) and game.party[5].beast and game.party[5].profession == "Spirit Wolf"
    game.active = 5
    assert not game.leader.beast                                      # a hero walks ahead on the map
    game.open_levelup()
    assert game.levelup is None                                      # nothing to choose
    beast.gain_xp(beast.xp_next, auto=False)
    game._tell_levels()
    assert any("grows: level" in line for line in game.log[-3:]) and not beast.new_levels


def test_beasts_and_waiting_heroes_are_saved(game, world):
    p = game.rpg
    p.waiting.append(p.members[5])
    p.remove(p.members[5])
    p.add(rpg.spirit_beast("phoenix", "Ling", seed=4, level=21))
    p.pouch.append(rpg.spirit_beast("fox", seed=5))
    p.members[5].follow_instinct()
    p.members[5].core = 2
    data = save.to_dict(game)
    again = save.restore(data, world).rpg
    beast = again.members[5]
    assert isinstance(beast, rpg.SpiritBeast) and beast.kind.key == "phoenix" and beast.master == "Ling" and beast.age == "grown"
    a, b = beast.sheet(), p.members[5].sheet()
    assert a == b and beast.arts == p.members[5].arts and beast.core == 2
    data["party"][5] = {k: v for k, v in data["party"][5].items() if k not in ("arts", "core")}      # from before beasts learned
    assert save.restore(data, world).rpg.members[5].art_points == 6
    assert [m.name for m in again.waiting] == [m.name for m in p.waiting] and again.pouch[0].sheet() == p.pouch[0].sheet()
    del data["pouch"], data["waiting"]                              # a save from before there were beasts
    assert save.restore(data, world).rpg.pouch == []


def test_the_window_shows_beasts(game):
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
    pygame = pytest.importorskip("pygame")
    from gameui import art
    from gameui.app import TABS, App
    app = App(game, size=(1280, 800))

    def key(k):
        app.handle(pygame.event.Event(pygame.KEYDOWN, key=k, mod=0, unicode=""))
        app.draw()
    game.rpg.remove(game.rpg.members[5])
    wolf, fox = rpg.spirit_beast("wolf", "Ling", seed=4, level=3), rpg.spirit_beast("fox", seed=5)
    game.rpg.add(wolf)
    game.rpg.pouch.append(fox)
    game.active = 5
    game.refresh()
    for tab in range(len(TABS)):
        app.tab = tab
        app.draw()
    key(pygame.K_p)
    assert app.dialog is not None and len(app.dialog.rows) == 2
    key(pygame.K_2)                                                   # the fox ...
    key(pygame.K_1)                                                   # ... instead of the wolf
    assert fox in game.rpg.members and game.rpg.pouch == [wolf]
    key(pygame.K_p)
    key(pygame.K_2)
    key(pygame.K_f)
    key(pygame.K_RETURN)
    assert not game.rpg.pouch
    was = art.INK
    for ink in (not was, was):                                        # pixels and ink
        art.set_ink(ink)
        assert all(art.figure((f"beast:{kind}", "female", age), 32) is not None for kind in KINDS for age in AGES)


def test_a_beast_is_taught_and_fed_in_the_window(game):
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    pygame = pytest.importorskip("pygame")
    from gameui.app import App
    app = App(game, size=(1280, 800))

    def key(k):
        app.handle(pygame.event.Event(pygame.KEYDOWN, key=k, mod=0, unicode=""))
        app.draw()
    game.rpg.remove(game.rpg.members[5])
    crane = rpg.spirit_beast("crane", "Ling", seed=4, level=20)
    game.rpg.add(crane)
    game.active = 5
    game.refresh()
    assert game.party[5].owes_choices and game.party[5].art_points == 6
    key(pygame.K_v)                                                   # Level opens the arts of a beast
    assert len(app.dialog.rows) == 8
    key(pygame.K_1)
    key(pygame.K_1)
    key(pygame.K_1)                                                   # the third depth is still shut
    assert crane.arts == {"fierce_blood": 2} and "ancient" in game.log[-1]
    key(pygame.K_8)
    assert not crane.art_points and not game.party[5].owes_choices
    key(pygame.K_ESCAPE)
    key(pygame.K_3)
    assert len(app.dialog.choices) == 1                              # nothing to feed it with
    key(pygame.K_ESCAPE)
    game.rpg.members[0].give("bright_dust", rpg.CORE_PIECES)
    game.refresh()
    key(pygame.K_ESCAPE)
    key(pygame.K_1)
    key(pygame.K_3)
    key(pygame.K_RETURN)
    assert crane.core == 2 and game.rpg.members[0].count("bright_dust") == 0


def test_heroes_wait_at_the_inn(game):
    town = next(game.book.at(s.id) for s in game.world.sites if game.book.at(s.id) is not None and game.book.at(s.id).inn)
    hero = game.rpg.members[5]
    assert not game.leave_behind(hero)                                    # only at an inn
    game.town, game.town_service = town, "inn"
    assert game.leave_behind(hero) and game.rpg.waiting == [hero] and len(game.party) == 5
    assert game.fetch(hero) and len(game.party) == 6
