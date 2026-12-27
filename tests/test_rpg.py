"""Characters and combat (worldgen.rpg)."""
import random

import pytest

from worldgen.core import py_rng
from worldgen.data import fauna
from worldgen.data.races import RACE_BY_KEY, RACES, RETIRED
from worldgen.rpg import (BRANCH_BY_KEY, CRAFT_SKILLS, CLASSES, DIVINE, HIGHER_DAOS, ELEMENT_BY_KEY, ELEMENTS, GRANDMASTER, LEGENDARY, LEGENDS,
                          PATH_BY_KEY, PATHS, cast, ITEM_BY_KEY, ITEMS, PLAYABLE, PROFILE_BY_KEY, SAMPLE_MONSTERS, SKILL_BY_KEY,
                          SPELL_BY_KEY, SPELLS, Attack, Breathe, Cast, Defend, Dice, Dispel, Encounter, Flee, Hide,
                          MASTER, TIERS, Monster, MonsterTemplate, Party, UseItem, cast_outside_combat, create_character,
                          use_item_outside_combat,
                          create_party, eligible_classes, encounter_from_creatures, points_needed)
from worldgen.rpg import dao
from worldgen.rpg import rules as R
from worldgen.rpg.actor import Condition
from worldgen.rpg.character import _FIRST_SPELLS
from worldgen.rpg.items import STARTING_KIT
from worldgen.rpg.monsters import _KIND
from worldgen.rpg.races import OLD_PROFILES
from worldgen.rpg.spells import spell as get_spell
from worldgen.rpg.tiers import HIDE_AND_STRIKE

PARTY = [("Brenna", "dwarf", "fighter"), ("Kara", "human", "valkyrie", "female"), ("Tok", "lizardman", "samurai"),
         ("Sil", "elf", "mage"), ("Odo", "gnome", "priest"), ("Miu", "felpurr", "thief")]


def party_at(level, seed=1, specs=PARTY):
    party = create_party(specs, seed=seed)
    rng = py_rng("test", seed, level)
    for m in party:
        m.rise_to(level, rng)
    return party


def dummy(level=1, hp=1000, **kw):
    """A monster that just stands there."""
    t = MonsterTemplate.derive("dummy", level, ("monster",), hp=f"{hp}", attacks=[dict(name="tap", damage="1")], **kw)
    return t.spawn(random.Random(1))


# ------------------------------------------------------------------- data
def test_dice():
    d = Dice.parse("2d6+1")
    assert (d.n, d.sides, d.bonus, d.minimum, d.maximum) == (2, 6, 1, 3, 13) and str(d) == "2d6+1"
    assert Dice.parse("7").roll(random.Random(1)) == 7 and Dice.parse("1d4-1").bonus == -1
    rng = random.Random(3)
    assert all(3 <= d.roll(rng) <= 13 for _ in range(200))
    with pytest.raises(ValueError):
        Dice.parse("two dice")


def test_every_civilised_race_is_playable():
    civilised = {r.key for r in RACES if r.civilized}
    assert civilised == set(OLD_PROFILES) and RETIRED < civilised              # older characters live on
    assert PLAYABLE == ("human", "dwarf", "elf", "yao", "half_dwarf", "half_elf", "half_yao") and set(PLAYABLE) <= set(RACE_BY_KEY)
    for p in PROFILE_BY_KEY.values():
        assert 52 <= sum(p.attributes.values()) <= 66, p.key
        assert set(p.resist) == set(R.REALMS)


def test_tables_refer_to_things_that_exist():
    assert len(CLASSES) == 14 and len(SPELLS) == 96 and len({s.key for s in SPELLS}) == 96
    for realm in R.REALMS:
        assert sum(s.realm == realm for s in SPELLS) >= 11
    for it in ITEMS:
        assert it.spell is None or it.spell in SPELL_BY_KEY
        assert it.skill is None or it.skill in SKILL_BY_KEY
    for cls, kit in STARTING_KIT.items():
        assert all(k in ITEM_BY_KEY for k in kit)
    for book, keys in _FIRST_SPELLS.items():
        assert all(k in SPELL_BY_KEY and book in SPELL_BY_KEY[k].books and SPELL_BY_KEY[k].level == 1 for k in keys)
    for k in _KIND.values():
        assert all(s in SPELL_BY_KEY for s in k.get("spells", ()))
    for book in ("thaumaturgy", "theology", "alchemy", "theosophy"):
        levels = {s.level for s in SPELLS if book in s.books}
        assert levels == set(range(1, 8)), book


# -------------------------------------------------------------- characters
def test_every_race_can_take_every_class():
    for race in PLAYABLE:
        for c in CLASSES:
            ch = create_character("X", race, c.key, "female", seed=5)
            assert all(ch.attributes[a] >= v for a, v in c.requirements.items())
            assert all(v <= 18 for v in ch.attributes.values())
            assert ch.bonus_points >= points_needed(race, c.key, "female", blood=ch.blood)
            assert ch.hp == ch.max_hp >= 1 and ch.level == 1
            if c.spell_start == 1 and c.spellbooks:
                assert ch.spells and any(v[1] > 0 for v in ch.sp.values())
            else:
                assert not ch.spells
            ch.sheet()


def test_creation_rules():
    a = create_character("Vi", "felpurr", "samurai", seed=7)
    b = create_character("Vi", "felpurr", "samurai", seed=7)
    assert a.sheet() == b.sheet()
    assert create_character("Vi", "felpurr", "samurai", seed=8).sheet() != a.sheet()
    with pytest.raises(ValueError):
        create_character("Bo", "lizardman", "bishop", bonus=5)
    assert "fighter" in eligible_classes("human", 6) and "ninja" not in eligible_classes("human", 6)
    ch = create_character("Al", "human", "mage", sex="male", bonus=10, allocate={"vit": 4})
    assert ch.attributes["vit"] == 13 and ch.attributes["int"] >= 12
    assert sum(ch.attributes[a] for a in R.ATTRIBUTES[:-1]) == 59 + 10
    # by default the sex changes neither the attributes nor the choice of profession
    from worldgen.rpg import starting_attributes
    assert points_needed("human", "fighter") == points_needed("human", "fighter", "female") == 3
    assert starting_attributes("human", "female") == starting_attributes("human", "male")
    assert eligible_classes("human", 30, sex="male") == eligible_classes("human", 30, sex="female")
    assert create_character("Bo", "human", "valkyrie", sex="male").cls.key == "valkyrie"
    eve = create_character("Eve", "human", "thief", sex="female", bonus=4, allocate={"vit": 1})
    adam = create_character("Adam", "human", "thief", sex="male", bonus=4, allocate={"vit": 1})
    assert all(eve.attributes[a] == adam.attributes[a] for a in R.ATTRIBUTES[:-1])
    # the rules of the original stay available as switches
    old = R.Rules(sex_modifiers=True, valkyrie_female_only=True)
    assert points_needed("human", "fighter", "female", old) == 5
    assert "valkyrie" not in eligible_classes("human", 30, sex="male", rules=old)
    with pytest.raises(ValueError):
        create_character("Bo", "human", "valkyrie", sex="male", rules=old)
    eve = create_character("Eve", "human", "thief", sex="female", bonus=4, allocate={"vit": 1}, rules=old)
    assert eve.attributes["str"] == adam.attributes["str"] - 2 and eve.attributes["per"] == adam.attributes["per"] + 1


def test_experience_and_level_up():
    for c in CLASSES:
        xs = [c.xp_for_level(n) for n in range(1, 30)]
        assert xs[0] == 0 and all(b > a for a, b in zip(xs, xs[1:]))
        assert c.level_for_xp(c.xp_for_level(9)) == 9 and c.level_for_xp(c.xp_for_level(9) - 1) == 8
    ch = create_character("Brenna", "dwarf", "fighter", seed=1)
    hp = ch.max_hp
    assert ch.gain_xp(999) == [] and ch.level == 1
    ups = ch.gain_xp(1)
    assert len(ups) == 1 and ch.level == 2 and ch.max_hp == hp + ups[0].hp and ups[0].attributes
    ups = ch.rise_to(10)
    assert ch.level == 10 and len(ups) == 8
    assert ch.skill("sword") > 50 and ch.skill_tier("sword") == MASTER
    assert len(ch.attack_profiles()[0:1]) == 1 and ch.attack_profiles()[0].attacks == 2


def test_level_up_by_hand():
    ch = create_character("Sil", "elf", "mage", seed=2)
    known = len(ch.spells)
    ch.xp = ch.xp_next
    assert ch.can_level_up
    up = ch.level_up(auto_train=False, auto_spells=False)
    assert up.skill_points == ch.skill_points > 0 and ch.spell_picks >= 1 and len(ch.spells) == known
    before = ch.skill("artifacts")
    assert ch.train("artifacts", 3) == 3 and ch.skill("artifacts") == before + 3 * ch.rules.study_per_point
    with pytest.raises(ValueError):
        ch.train("fire_magic", 1)               # a spell family grows by casting
    with pytest.raises(ValueError):
        ch.train("sword", 1)                    # mages do not learn the sword
    with pytest.raises(ValueError):
        ch.train("snake_speed", 1)              # personal skills open at level 8
    choice = ch.learnable_spells()[0]
    assert choice.level == 1
    with pytest.raises(ValueError):
        ch.learn_spell("nuclear_blast")
    picks = ch.spell_picks
    ch.learn_spell(choice.key)
    assert choice.key in ch.spells and ch.spell_picks == picks - 1


def test_spell_levels_and_power():
    mage = create_character("Sil", "elf", "mage", seed=2)
    samurai = create_character("Tok", "human", "samurai", seed=2)
    bishop = create_character("Bix", "elf", "bishop", seed=2)
    # hybrids wait for their first spells: level 3, the Shadow Assassin level 5
    assert [samurai.cls.spell_level(n) for n in (1, 2, 3, 5)] == [0, 0, 1, 2]
    assert create_character("N", "human", "ninja", seed=2).cls.spell_level(4) == 0
    assert {SPELL_BY_KEY[k].books[0] for k in bishop.spells} >= {"theology"}
    # the skill in a family opens its spell levels: 18, 36, 54, 72, 90, 98
    for skill, top in ((0, 1), (17, 1), (18, 2), (54, 4), (97, 6), (98, 7)):
        mage.skills["fire_magic"] = skill
        assert mage.family_level("fire_magic") == top
        fire = [s.level for s in SPELLS if s.family == "fire_magic" and "thaumaturgy" in s.books and s.level <= top]
        assert max(s.level for s in mage.learnable_spells() + [SPELL_BY_KEY[k] for k in mage.spells]
                   if s.family == "fire_magic") == max(fire)
    # a spell of level X at power Y needs character level X + Y - 1
    eb, fireball = SPELL_BY_KEY["energy_blast"], SPELL_BY_KEY["fireball"]
    mage.learn_spell("fireball", force=True)
    for level, p1, p3 in ((1, 1, 1), (3, 3, 1), (4, 4, 2), (9, 7, 7), (30, 7, 7)):
        mage.level = level
        assert (mage.power_limit(eb), mage.power_limit(fireball)) == (p1, p3)
    mage.level = 2
    mage.sp["fire"] = [5, 5]
    assert mage.max_power(eb) == 2              # 2 points per power level
    mage.pay(eb, 2)
    assert mage.sp["fire"][0] == 1


def test_equipment():
    mage = create_character("Sil", "elf", "mage", seed=2)
    fighter = create_character("Brenna", "dwarf", "fighter", seed=2)
    faerie = create_character("Pip", "faerie", "fighter", seed=2)
    for bad in ("long_sword", "plate_mail", "heater_shield", "leather_cuirass"):
        with pytest.raises(ValueError):
            mage.equip(bad)
    with pytest.raises(ValueError):
        faerie.equip("chain_hauberk")           # too heavy to fly in
    with pytest.raises(ValueError):
        faerie.equip("halberd")                 # small frame
    with pytest.raises(ValueError):
        fighter.equip("katana")
    ac = fighter.armor_class()
    fighter.equip("plate_mail")
    assert fighter.armor_class() == ac - 4      # plate 6 replaces leather 2
    assert fighter.equipment["offhand"].key == "buckler"
    fighter.equip("halberd")
    assert fighter.equipment["offhand"] is None and fighter.attack_profiles()[0].reach == R.EXTENDED
    assert any(i.key == "buckler" for i in fighter.inventory)
    samurai = create_character("Tok", "human", "samurai", seed=2)
    assert [p.name for p in samurai.attack_profiles()] == ["Miao Dao", "Willow Leaf Dao"]
    monk = create_character("Mo", "human", "monk", seed=2)
    assert monk.attack_profiles()[0].skill == "hands_feet"
    weak = create_character("W", "faerie", "mage", seed=2)
    for _ in range(12):
        weak.give("tower_shield")
    assert weak.encumbrance == 4 and weak.encumbrance_ac == 4 and weak.encumbrance_to_hit == -30


def test_class_change():
    ch = create_character("Odo", "gnome", "priest", seed=3)
    ch.gain_xp(ch.cls.xp_for_level(8))
    spells, hp, divine = set(ch.spells), ch.max_hp, ch.skill("divine_magic")
    for a in ("str", "int", "vit", "dex", "spd", "pie", "per"):
        ch.attributes[a] = 18
    ch.change_class("lord")
    assert ch.cls_key == "lord" and ch.level == 1 and ch.xp == 0
    assert ch.spells == spells and ch.max_hp == hp and ch.skill("divine_magic") == divine
    assert ch.attributes["per"] == 14 and ch.attributes["str"] == 12      # back to the new minimums
    assert ch.past_classes == [("priest", 8)]
    with pytest.raises(ValueError):
        ch.change_class("ninja")


def test_healing_outside_combat_and_rest():
    party = party_at(3)
    odo, brenna = party.members[4], party.members[0]
    brenna.hp = 1
    heal = SPELL_BY_KEY["heal_wounds"]
    before = odo.sp["divine"][0]
    ev = cast_outside_combat(odo, heal, 1, brenna)
    assert brenna.hp > 1 and odo.sp["divine"][0] == before - heal.cost and ev[-1].kind == "heal"
    with pytest.raises(ValueError):
        cast_outside_combat(party.members[3], SPELL_BY_KEY["energy_blast"])
    party.rest()
    assert odo.sp["divine"][0] == odo.sp["divine"][1]


# ----------------------------------------------------------------- monsters
def test_derived_monsters_grow_with_level():
    def power(level):
        t = MonsterTemplate.derive("thing", level, ("monster",), group=(2, 4))
        return t.hp.mean, t.attacks[0].damage.mean * t.attacks[0].attacks, -t.ac, t.xp
    for level in range(1, 18):
        low, high = power(level), power(level + 3)
        assert all(b >= a for a, b in zip(low, high)) and high[0] > low[0] and high[1] > low[1], level
    alone = MonsterTemplate.derive("thing", 8, group=(1, 1))
    pack = MonsterTemplate.derive("thing", 8, group=(3, 6))
    assert alone.hp.mean > 2 * pack.hp.mean and alone.xp > 2 * pack.xp
    undead = MonsterTemplate.derive("ghoul", 6, ("undead",))
    assert R.POISONED in undead.immune and undead.crit_immune and undead.resist["mental"] >= 80


def test_every_fauna_creature_can_fight():
    assert len(fauna.FAUNA) > 200
    rng = random.Random(1)
    for c in fauna.FAUNA:
        t = MonsterTemplate.from_creature(c)
        assert t.level == c.level and t.attacks and t.hp.mean >= 2
        assert ("flying" in t.kinds) == (c.medium == fauna.AIR)
        m = t.spawn(rng)
        assert m.hp >= 1 and m.attack_profiles()
    big = MonsterTemplate.from_creature({"key": "cave_bear", "level": 6, "kind": "animal"})
    assert big.size == "large"
    custom = MonsterTemplate.from_creature({"key": "wasp", "level": 2, "kinds": ["insect"], "hp": "2d4", "ac": 5})
    assert str(custom.hp) == "2d4" and custom.ac == 5


# ------------------------------------------------------------------- combat
def test_combat_is_deterministic():
    logs = []
    for _ in range(2):
        party = party_at(2, seed=4)
        rng = py_rng("foes")
        fight = Encounter(party, [SAMPLE_MONSTERS["giant_rat"].spawn_group(rng, 4),
                                  SAMPLE_MONSTERS["kobold_raider"].spawn_group(rng, 3)], seed=11)
        logs.append(fight.run().log)
    assert logs[0] == logs[1] and "victorious" in logs[0] or "fallen" in logs[0]


def test_rows_and_reach():
    """The range chart of the manual: short 1-3 -> groups 1-2, extended all -> 1-2, thrown all -> 1-3, long all."""
    party = party_at(1)
    brenna, kara, tok, sil, odo, miu = party.members
    groups = [[dummy(), dummy()], [dummy()], [dummy()], [dummy()]]
    fight = Encounter(party, groups, seed=1)
    assert [fight.distance(brenna, g[0]) for g in groups] == [R.SHORT, R.SHORT, R.THROWN, R.LONG]
    assert [fight.distance(miu, g[0]) for g in groups] == [R.EXTENDED, R.EXTENDED, R.THROWN, R.LONG]
    assert fight.distance(groups[1][0], brenna) == R.SHORT and fight.distance(groups[1][0], miu) == R.EXTENDED
    assert fight.options(brenna)["attack_groups"] == [0, 1]       # long sword
    assert fight.options(kara)["attack_groups"] == [0, 1]         # spear
    assert fight.options(miu)["attack_groups"] == []              # dagger from the back row
    miu.give("throwing_knife", 5)
    miu.equip("throwing_knife")
    assert fight.options(miu)["attack_groups"] == [0, 1, 2]
    miu.give("arrow", 20)
    miu.equip("short_bow")
    assert fight.options(miu)["attack_groups"] == [0, 1, 2, 3]
    assert fight.options(odo)["attack_groups"] == [0, 1, 2, 3]    # casters start with a sling
    odo.equip("mace")
    ev = fight.round({m: Defend() for m in party} | {odo: Attack(0)})
    assert any(e.kind == "wait" and e.actor is odo for e in ev)   # mace cannot reach from the back
    # when the front groups fall the next ones move up
    for g in groups[:2]:
        for m in g:
            m.die()
    assert fight.distance(brenna, groups[2][0]) == R.SHORT
    # when the front row falls the back row is in front
    for m in (brenna, kara, tok):
        m.die()
    assert fight.distance(miu, groups[2][0]) == R.SHORT


def test_attack_modes_and_penetration():
    """Manual p. 60: thrust -2 to hit, +2 to penetrate, +1 damage; melee -4, -4, double damage ..."""
    assert R.ATTACK_MODES["thrust"] == (-2, 2, 1) and R.ATTACK_MODES["melee"] == (-4, -4, 0)
    assert R.ATTACK_MODES["kick"] == (-2, 0, 2) and R.ATTACK_MODES["lash"] == (2, -2, 0)
    party = party_at(6)
    brenna = party.members[0]
    brenna.element = None                                       # metal would pierce
    soft, hard = dummy(1, ac=10), dummy(1, ac=-8)
    fight = Encounter(party, [[soft], [hard]], seed=4)
    prof = brenna.attack_profiles()[0]
    hit = fight.to_hit_chance(brenna, soft, prof, "swing")
    assert fight.to_hit_chance(brenna, soft, prof, "thrust") == hit - 10
    assert fight.penetrate_chance(brenna, soft, prof, "swing") == 100
    swing, thrust = (fight.penetrate_chance(brenna, hard, prof, m) for m in ("swing", "thrust"))
    assert swing == 73 and thrust == 83 and fight.penetrate_chance(brenna, hard, prof, "melee") == 53
    assert fight.to_hit_chance(brenna, hard, prof) < hit
    stay = {m: Defend() for m in party}
    kinds = set()
    for _ in range(30):
        kinds |= {e.kind for e in fight.round(stay | {brenna: Attack(hard)}) if e.actor is brenna}
    assert {"hit", "miss", "glance"} <= kinds


def test_miss_chance_and_hit_points_follow_the_class():
    fighter = create_character("F", "human", "fighter", "male", seed=3)
    mage = create_character("M", "human", "mage", "male", seed=3)
    extra = R.DEFAULT_RULES.starting_hp_bonus                          # once, on top of the class dice
    assert extra == 6
    assert 6 + extra <= fighter.max_hp <= 12 + extra and 1 + extra <= mage.max_hp <= 6 + extra
    assert 95 <= fighter.miss_chance <= 98 and 97 <= mage.miss_chance <= 99
    for ch in (fighter, mage):
        ch.gain_xp(ch.cls.xp_for_level(20))
    assert 100 - 20 * 5 <= fighter.miss_chance <= 100 - 20 * 2 and 100 - 20 * 3 <= mage.miss_chance <= 100 - 20
    assert fighter.to_hit_base() > mage.to_hit_base() + 10
    before = fighter.miss_chance
    fighter.gain_xp(fighter.cls.xp_for_level(24) - fighter.xp)
    assert fighter.level == 24 and fighter.miss_chance == before        # no gain past level 20
    # a change of profession keeps the miss chance; regained levels bring 1 hit point each
    hp = fighter.max_hp
    for a in ("int", "dex", "spd", "per", "vit"):
        fighter.attributes[a] = 18
    fighter.change_class("samurai")
    assert fighter.miss_chance == before and fighter.highest_level == 24
    fighter.gain_xp(fighter.cls.xp_for_level(5))
    assert fighter.level == 5 and fighter.max_hp == hp + 4
    # the experience tables of the game
    from worldgen.rpg import CLASS_BY_KEY
    assert CLASS_BY_KEY["thief"].xp_for_level(11) == 460800 and CLASS_BY_KEY["thief"].xp_for_level(13) == 910800
    assert CLASS_BY_KEY["bishop"].xp_for_level(12) == 768000 + 445000


def test_attack_spell_and_conditions():
    party = party_at(5)
    brenna, kara, tok, sil, odo, miu = party.members
    foes = [dummy(3), dummy(3), dummy(3)]
    fight = Encounter(party, [foes], seed=3, surprised=True)
    sil.learn_spell("sleep", force=True)
    sil.skills["oratory"] = 100
    sp_before = sil.sp["mental"][0]
    for _ in range(6):
        ev = fight.round({m: Defend() for m in party} | {sil: Cast("sleep", 1, 0)})
        if any(e.kind == "condition" and e.detail == R.ASLEEP for e in ev):
            break
    assert sil.sp["mental"][0] < sp_before
    sleeper = next(f for f in foes if f.has(R.ASLEEP))
    hp = sleeper.hp
    ev = fight.round({m: Defend() for m in party} | {brenna: Attack(sleeper)})
    hits = [e for e in ev if e.kind == "hit" and e.actor is brenna]
    first = next(e for e in ev if e.actor is brenna and e.target is sleeper)
    assert hits and first.kind == "hit"                                            # the helpless are always hit
    assert sleeper.hp < hp and not sleeper.has(R.ASLEEP)                           # and wake up
    # poison ticks at the end of each round and wears off
    foes[0].add_condition(R.POISONED, 2, 1)
    hp = foes[0].hp
    ev = fight.round({m: Defend() for m in party})
    assert any(e.kind == "poison" for e in ev) and foes[0].hp < hp
    fight.round({m: Defend() for m in party})
    assert not foes[0].has(R.POISONED)
    # silence stops the spoken word
    sil.add_condition(R.SILENCED, 3)
    ev = fight.round({m: Defend() for m in party} | {sil: Cast("sleep", 1, 0)})
    assert any(e.detail == R.SILENCED for e in ev) and not any(e.kind == "cast" for e in ev)


def test_damage_spell_scales_with_power_and_resistance():
    party = party_at(12)
    for m in party:
        m.branches.clear()                      # no ripostes, no stronger spells
    sil = party.members[3]
    sil.skills.update(fire_magic=100, oratory=100)
    sil.sp["fire"] = [500, 500]
    weak, tough = dummy(1, resist={"fire": 0}), dummy(1, resist={"fire": 100})
    fight = Encounter(party, [[weak], [tough]], seed=5)
    stay = {m: Defend() for m in party}
    fight.round(stay | {sil: Cast("energy_blast", 1, weak)})
    one = 1000 - weak.hp
    weak.hp = 1000
    fight.round(stay | {sil: Cast("energy_blast", 7, weak)})
    assert 1 <= one <= 7 and 7 <= 1000 - weak.hp <= 49 and sil.sp["fire"][0] == 500 - 2 - 14
    fight.round(stay | {sil: Cast("energy_blast", 7, tough)})
    assert tough.hp == 1000


def test_kill_spells_clouds_and_summons():
    party = party_at(14)
    brenna, kara, tok, sil, odo, miu = party.members
    for m in (sil, odo):
        for family in m.families:
            m.skills[family] = 100
        m.skills["oratory"] = 100
        for r in R.REALMS:
            m.sp[r] = [900, 900]
    for key in ("firestorm", "create_life" if False else "conjuration"):
        sil.learn_spell(key, force=True)
    odo.learn_spell("dispel_undead", force=True)
    zombies = [MonsterTemplate.derive("zombie", 3, ("undead",), hp="500").spawn(random.Random(i)) for i in range(4)]
    wolves = [dummy(2), dummy(2)]
    fight = Encounter(party, [zombies, wolves], seed=2)
    stay = {m: Defend() for m in party}
    ev = fight.round(stay | {odo: Cast("dispel_undead", 7, 1)})
    assert all(w.alive for w in wolves) and any(e.kind == "no_effect" for e in ev)   # wolves are not undead
    for _ in range(4):
        fight.round(stay | {odo: Cast("dispel_undead", 7, 0)})
    assert sum(not z.alive for z in zombies) >= 3
    ev = fight.round(stay | {sil: Cast("firestorm", 2, wolves[0])})
    assert len(fight.monsters.clouds) == 1 and all(w.hp < 1000 for w in wolves)
    hp = wolves[0].hp
    ev = fight.round(stay)
    assert wolves[0].hp < hp and any("Firestorm" in e.text for e in ev)
    for _ in range(4):
        fight.round(stay)
    assert not fight.monsters.clouds
    n = len(fight.party.actors)
    ev = fight.round(stay | {sil: Cast("conjuration", 3)})
    summoned = [a for a in fight.party.actors if a.summoned]
    assert len(fight.party.actors) == n + 1 and summoned[0].level == 9 and fight.side_of(summoned[0]) is fight.party
    ev = fight.round(stay)
    assert any(e.actor is summoned[0] and e.kind in ("hit", "miss") for e in ev)      # it fights for the party


def test_class_abilities_in_combat():
    specs = [("Lo", "human", "lord"), ("Nin", "human", "ninja"), ("Dra", "dracon", "fighter"), ("Bar", "hobbit", "bard")]
    party = party_at(9, specs=specs)
    lord, ninja, dracon, bard = party.members
    dracon.branches.clear()                     # no ripostes: only the breath may hit
    ninja.skills["ninjutsu"] = 100
    ghouls = [MonsterTemplate.derive("ghoul", 2, ("undead",), hp="300").spawn(random.Random(i)) for i in range(3)]
    fight = Encounter(party, [ghouls], seed=6, surprised=True)
    stay = {m: Defend() for m in party}
    opts = fight.options(ninja)
    assert opts["hide"] and fight.options(lord)["dispel"] and fight.options(dracon)["breathe"]
    for _ in range(5):
        fight.round(stay | {ninja: Hide()})
        if ninja.has(R.HIDDEN):
            break
    assert ninja.has(R.HIDDEN)
    ev = fight.round(stay | {ninja: Attack(0)})
    assert not ninja.has(R.HIDDEN)
    stamina = dracon.stamina
    ev = fight.round(stay | {dracon: Breathe(0)})
    assert len([e for e in ev if e.kind == "hit" and e.actor is dracon]) == sum(g.in_fight for g in ghouls)
    assert dracon.stamina < stamina
    for _ in range(6):
        fight.round(stay | {lord: Dispel(0)})
    assert sum(not g.alive for g in ghouls) >= 2
    if not fight.winner:
        lute = next(i for i in bard.inventory if i.key == "lute")
        ev = fight.round(stay | {bard: UseItem(lute, 0)})
        assert lute in bard.inventory and any(e.kind in ("use", "fizzle") and e.actor is bard for e in ev)


def test_items_in_combat():
    party = party_at(2)
    brenna = party.members[0]
    potion = brenna.give("heal_potion")
    brenna.hp = 1
    fight = Encounter(party, [[dummy()]], seed=1)
    fight.round({m: Defend() for m in party} | {brenna: UseItem(potion, brenna)})
    assert brenna.hp > 1 and potion not in brenna.inventory


def test_victory_gives_experience_and_gold():
    party = party_at(4)
    rng = py_rng("foes", 2)
    fight = Encounter(party, [SAMPLE_MONSTERS["kobold_raider"].spawn_group(rng, 4)], seed=2)
    xp = [m.xp for m in party]
    gold = party.gold
    res = fight.run()
    assert res.winner == "party" and res.xp > 0 and res.gold > 0 and fight.round() == []
    alive = party.alive
    assert all(m.xp == x + res.xp_each for m, x in zip(party, xp) if m.alive)
    assert res.xp_each == res.xp // len(alive) and party.gold == gold + res.gold
    assert res.events[-1].kind in ("loot", "level_up", "victory") and fight.state()["winner"] == "party"
    assert all(isinstance(e.to_dict()["text"], str) for e in res.events)


def _chase(*species, level=5, count=2, seed=1):
    from worldgen.data.fauna import BY_KEY
    return encounter_from_creatures(party_at(level), [(BY_KEY[s], count) for s in species], seed=seed)


def _hurt(actors, share):
    for a in actors:
        a.hp = max(1, round(a.max_hp * share))


def test_four_natures_decide_who_follows():
    from worldgen.data.behavior import nature_of
    assert {k: nature_of(k) for k in ("deer", "clay_man", "dragon", "orc", "black_bear", "wolf", "bushwacker")} == {
        "deer": "timid", "clay_man": "territorial", "dragon": "territorial", "orc": "normal", "black_bear": "normal",
        "wolf": "hunter", "bushwacker": "hunter"}
    easy = _chase("deer").flee_chance()
    assert easy == 90 and not _chase("deer").pursuers()
    orcs = _chase("orc")                                       # normal: only when they are well and the party is not
    assert not orcs.pursuers() and orcs.flee_chance() == easy
    _hurt(orcs.members, 0.4)
    assert orcs.pursuers() and orcs.flee_chance() < easy
    _hurt(orcs.monsters.actors, 0.3)
    assert not orcs.pursuers()
    guards = _chase("clay_man")                                # territorial: as long as they are not badly hurt
    assert guards.pursuers() and guards.flee_chance() < easy
    _hurt(guards.monsters.actors, 0.3)
    assert not guards.pursuers()
    wolves = _chase("wolf")                                    # hunters: always
    _hurt(wolves.monsters.actors, 0.1)
    assert wolves.pursuers() and wolves.flee_chance() < 60
    both = _chase("deer", "wolf")
    assert {t.template.key for t in both.pursuers()} == {"wolf"}
    for t in both.pursuers():
        t.add_condition("asleep", 3)
    assert both.flee_chance() == easy and not both.pursuers()   # the hunters sleep
    lair = _chase("wolf")
    lair.foes_stay = True
    assert lair.flee_chance() == easy
    wolf = _chase("wolf").flee_chance()
    assert _chase("wolf", level=1).flee_chance() < wolf and _chase("wolf", count=9).flee_chance() < wolf


def test_timid_creatures_run_away_themselves():
    fight = _chase("deer", level=1, count=4)
    for _ in range(12):
        fight.round({m: Defend() for m in fight.members})
    gone = [t for t in fight.monsters.actors if t.fled]
    assert len(gone) >= 3 and (fight.winner in (None, "party"))
    if fight.winner:
        assert fight.result.xp == 0 and "The foes are gone." in [e.text for e in fight.events]


def test_the_party_runs_together_and_a_failed_try_costs_a_free_attack():
    fight = _chase("wolf")
    assert fight.flee_chance(1) == max(5, fight.flee_chance(6) - 5 * fight.rules.flee_rearguard)
    failed = escaped = 0
    for seed in range(60):
        fight = _chase("wolf", count=1, seed=seed)
        before = fight.flee_chance()
        events = fight.round({m: Flee() for m in fight.members})
        assert sum(e.kind == "flee" or e.detail == "chased" for e in events) == 1         # one try for six runners
        if fight.winner == "fled":
            escaped += 1
            continue
        failed += 1
        assert fight.flee_tries == 1 and fight.flee_chance() > before - 1
        k = next(i for i, e in enumerate(events) if e.detail == "chased")
        assert events[k + 1].actor is fight.monsters.actors[0]                             # the free attack follows at once
    assert failed > 10 and escaped > 10


def test_flee_and_defeat():
    party = party_at(1)
    slow = [dummy(1, speed=1)]
    fight = Encounter(party, [slow], seed=1)
    for _ in range(10):
        fight.round({party.members[5]: Flee()})
        if fight.winner:
            break
    assert fight.winner == "fled" and fight.result.xp == 0
    party = party_at(1, seed=2)
    dragon = SAMPLE_MONSTERS["dragon"].spawn_group(py_rng("d"), 1)
    res = Encounter(party, [dragon], seed=1).run()
    assert res.winner == "monsters" and not party.alive and res.xp_each == 0


def test_fight_against_placed_creatures():
    class Placed:                       # the shape of worldgen.model.Creature
        def __init__(self, species, level):
            self.species, self.level = species, level
    wolf = fauna.BY_KEY["wolf"]
    party = party_at(wolf.level + 1)
    fight = encounter_from_creatures(party, [Placed("wolf", wolf.level)] * 3 + [(fauna.FAUNA[0], 2)], seed=3)
    assert [len(g) for g in fight.monsters.groups] == [3, 2]
    assert fight.monsters.groups[0][0].name == "Wolf 1"
    assert fight.run().winner in ("party", "monsters")
    # a hand-placed individual may be stronger than its species
    elder = encounter_from_creatures(party_at(1), [Placed("wolf", wolf.level + 4)], seed=3).monsters.groups[0][0]
    assert elder.level == wolf.level + 4 and elder.max_hp > fight.monsters.groups[0][0].max_hp
    assert MonsterTemplate.from_creature(wolf, level=9).level == 9


def test_items_outside_combat():
    party = party_at(2)
    brenna, sil = party.members[0], party.members[3]
    potion, bomb = brenna.give("heal_potion"), brenna.give("fire_bomb")
    brenna.hp = 1
    sp = {r: list(v) for r, v in sil.sp.items()}
    ev = use_item_outside_combat(brenna, potion)
    assert brenna.hp > 1 and potion not in brenna.inventory and [e.kind for e in ev][:2] == ["use", "cast"]
    with pytest.raises(ValueError):
        use_item_outside_combat(brenna, bomb)               # bombs are for battle
    assert bomb in brenna.inventory
    with pytest.raises(ValueError):
        use_item_outside_combat(brenna, "heal_potion")      # none left
    sil.skills["scribe"] = 100
    scroll = sil.give("scroll_armor_shield")
    use_item_outside_combat(sil, "scroll_armor_shield", target=brenna)
    assert brenna.has("armored") and scroll not in sil.inventory and sil.sp == sp   # no spell points spent
    with pytest.raises(ValueError):
        use_item_outside_combat(brenna, brenna.give("lute"))   # hostile song, and no bard


@pytest.mark.parametrize("level", [1, 4, 8, 12, 16])
def test_equal_level_is_a_fair_fight(level):
    """A party on autopilot beats creatures of its own level most of the time, but not unscathed,
    and creatures three levels above it are clearly more dangerous."""
    hostile = [c for c in fauna.FAUNA if not c.benign]

    def series(delta, trials=24):
        wins, lost = 0, 0.0
        for trial in range(trials):
            party = party_at(level, seed=trial)
            rng = py_rng("balance", level, delta, trial)
            pool = [c for c in hostile if abs(c.level - (level + delta)) <= 1]
            groups = []
            for _ in range(rng.randint(1, 2)):
                c = rng.choice(pool)
                groups.append((c, rng.randint(c.group[0], min(c.group[1], 6))))
            hp = sum(m.hp for m in party)
            res = encounter_from_creatures(party, groups, seed=trial).run()
            wins += res.winner == "party"
            lost += 1 - sum(m.hp for m in party) / hp
        return wins / trials, lost / trials

    win, lost = series(0)
    hard_win, hard_lost = series(3)
    assert win >= 0.75 and 0.03 <= lost <= 0.5, (win, lost)
    assert hard_lost > lost and hard_win <= win, (hard_win, hard_lost)
    assert hard_lost >= 0.2, hard_lost      # the starting bonus must not make the later game harmless


def test_experience_curve_has_no_dip():
    """An ordinary monster brings clearly more than one of the level below, up to the end of the doubling."""
    xp = [MonsterTemplate.derive("x", level=n, kinds=("animal",), size="medium", group=(2, 5)).xp for n in range(1, 12)]
    assert xp[1] >= xp[0] and all(1.6 <= b / a <= 2.4 for a, b in zip(xp[1:-1], xp[2:-1])), xp


@pytest.mark.parametrize("level", [1, 3, 5, 8, 12])
def test_fights_per_level(level):
    """One pack of the party's own level at a time: 12 to 28 fights bring the next level."""
    pool = [c for c in fauna.FAUNA if not c.benign and c.level == level]
    each = 0
    for trial in range(40):
        party = party_at(level, seed=trial)
        rng = py_rng("fights", level, trial)
        c = rng.choice(pool)
        each += encounter_from_creatures(party, [(c, rng.randint(c.group[0], min(c.group[1], 6)))], seed=trial).run().xp_each / 40
    need = sum(m.cls.xp_for_level(level + 1) - m.cls.xp_for_level(level) for m in party) / len(party)
    assert 12 <= need / each <= 28, need / each


def test_automatic_casters_reach_the_dungeon_spells():
    def grown(cls, race, level):
        ch = create_character("C", race, cls, bonus=12, seed=3)
        ch.rise_to(level)
        return ch
    assert SPELL_BY_KEY["levitate"].level == 5 and SPELL_BY_KEY["levitate"].cost == 12
    mage = grown("mage", "elf", 8)
    assert {"knock_knock", "detect_secret"} <= mage.spells and mage.family_level("fire_magic") >= 2
    assert "divine_trap" in grown("priest", "gnome", 6).spells
    assert "levitate" in grown("mage", "elf", 22).spells
    # who casts a lot and opens the tiers of a family first, as a player can, has it by level 11
    hero = create_character("H", "elf", "mage", bonus=12, seed=3)
    while "levitate" not in hero.spells and hero.level < 11:
        hero.use_skill("air_magic", random.Random(hero.level), lessons=60)
        hero.level_up(auto_train=False, auto_spells=False)
        if hero.tier_obstacle("air_magic") is None:
            hero.open_tier("air_magic")
        if any(s.key == "levitate" for s in hero.learnable_spells()):
            hero.learn_spell("levitate")
    assert "levitate" in hero.spells


@pytest.mark.parametrize("cls", ["mage", "priest", "alchemist", "psionic", "bishop"])
def test_casters_start_with_a_sling(cls):
    ch = create_character("C", "human", cls, bonus=30, seed=1)
    assert ch.equipment["weapon"].key == "sling" and ch.count("stone") == 40
    assert any(i.kind == "weapon" for i in ch.inventory)               # the melee weapon waits in the pack
    assert ch.equipment["offhand"] is None or ch.equipment["offhand"].kind != "weapon"


def test_a_new_party_survives_its_first_fights():
    """Four huge spiders (level 3) against a fresh party: dangerous in Wizardry, but not a coin flip."""
    spider = next(c for c in fauna.FAUNA if c.key == "huge_spider")
    wins = dead = 0
    for trial in range(30):
        party = party_at(1, seed=trial)
        wins += encounter_from_creatures(party, [(spider, 4)], seed=trial).run().winner == "party"
        dead += sum(not m.alive for m in party)
    assert wins >= 27 and dead <= 30, (wins, dead)


# ------------------------------------------------------- bosses and practice
def _killer(level=10, skill=100):
    ninja = create_character("Kage", "human", "ninja", seed=3)
    ninja.gain_xp(ninja.cls.xp_for_level(level), py_rng("killer"))
    ninja.skills["kirijutsu"] = skill
    ninja.stamina = ninja.max_stamina = 10_000
    return ninja


def test_a_killing_blow_only_wounds_a_boss():
    def fight(**kw):
        foe = dummy(1, 100_000, **kw)
        enc = Encounter(Party([_killer()]), [[foe]], seed=5)
        kinds = set()
        for _ in range(60):
            if enc.winner:
                break
            kinds |= {e.kind for e in enc.round({enc.party.actors[0]: Attack(foe)})}
        return foe, kinds

    foe, kinds = fight()
    assert "critical" in kinds and not foe.alive
    boss, kinds = fight(deathless=True)
    assert "wound" in kinds and "critical" not in kinds and boss.alive and boss.hp < boss.max_hp


def test_deadly_magic_only_wounds_a_boss():
    from worldgen.rpg.magic import kill
    boss, ev = dummy(5, 100, deathless=True), []
    killer = _killer()
    killer.element = None
    kill(boss, killer, ev, "is slain by magic", random.Random(1))
    assert boss.alive and boss.hp == 80 and boss.has(R.WEAKENED) and [e.kind for e in ev] == ["wound", "condition"]


def test_practice_needs_a_worthy_foe():
    def learned(foe_level):
        ninja = _killer(level=8)
        before = dict(ninja.skills)
        foe = dummy(foe_level, 100_000, crit_immune=True)
        enc = Encounter(Party([ninja]), [[foe]], seed=2)
        for i in range(80):
            enc.round({ninja: Hide() if i % 2 == 0 and not ninja.has(R.HIDDEN) else Attack(foe)})
        return {k for k in ninja.skills if ninja.skills[k] > before.get(k, 0)}

    assert learned(6) == {"hands_feet"} and not learned(5)          # hiding is never learned by use


def test_magic_outside_a_fight_teaches_nothing():
    priest = create_character("Odo", "gnome", "priest", seed=1)
    before = priest.skill("oratory")
    for _ in range(100):
        priest.restore_spell_points(50)
        priest.restore_stamina(50)
        cast_outside_combat(priest, SPELL_BY_KEY["heal_wounds"], rng=random.Random(_))
    assert priest.skill("oratory") == before


# ------------------------------------------------------------------- tiers
def test_a_tier_caps_practice_until_the_next_one_is_opened():
    ch = create_character("Brenna", "dwarf", "fighter", seed=1)
    rng = random.Random(1)
    ch.use_skill("sword", rng, lessons=2000)
    assert ch.skill("sword") == ch.skill_ceiling("sword") == 25
    assert ch.tier_obstacle("sword") == "needs level 3"
    for _ in range(2):
        ch.level_up(rng, auto_train=False)
    ch.skill_points = 4
    assert ch.tier_obstacle("sword") == "needs 5 points"
    with pytest.raises(ValueError):
        ch.open_tier("sword")
    ch.skill_points = 7
    assert ch.open_tier("sword") is TIERS[1] and ch.skill_points == 2 and ch.skill_ceiling("sword") == 50
    assert ch.tier_obstacle("sword") == "needs skill 50"
    ch.use_skill("sword", rng, lessons=2000)
    assert ch.skill("sword") == 50


def test_study_stops_at_the_tier_and_wastes_no_points():
    ninja = create_character("Kage", "human", "ninja", seed=3)
    ninja.skill_points, ninja.skills["kirijutsu"] = 20, 20
    assert ninja.train("kirijutsu", 20) == 2 and ninja.skill("kirijutsu") == 25 and ninja.skill_points == 18
    assert ninja.train("kirijutsu") == 0
    assert not ninja.use_skill("kirijutsu", random.Random(1), lessons=500)


def test_a_skill_from_before_the_tiers_keeps_its_value():
    ch = create_character("Brenna", "dwarf", "fighter", seed=1)
    ch.skills["sword"] = 60                                 # as an old save brings it
    assert ch.skill_tier("sword") == MASTER and ch.skill_ceiling("sword") == 75


def test_automatic_level_ups_open_tiers_and_save_for_the_next():
    for c in CLASSES:
        ch = create_character("X", "human", c.key, bonus=45, seed=2)
        ch.rise_to(13)
        assert ch.skill_points >= 0 and all(0 <= v <= ch.skill_ceiling(k) for k, v in ch.skills.items())
        assert max(ch.tiers.values()) >= MASTER, c.key


# ------------------------------------------- hiding, killing blows, versions
def sneak(cls, tier=0, level=3):
    ch = create_character("Kage", "human", cls, bonus=30, seed=3)
    ch.rise_to(level)
    ch.skills["ninjutsu"], ch.tiers["ninjutsu"] = 0, tier
    ch.branches.clear()
    return ch


def test_the_ninjutsu_ladder_starts_higher_for_ninja_and_thief():
    from worldgen.rpg.tiers import BEFORE_COMBAT, HIDE_AND_STRIKE, IN_COMBAT, IN_DARKNESS
    ladder = {cls: [sneak(cls, t).stealth for t in range(4)] for cls in ("ninja", "thief", "monk", "fighter")}
    assert ladder["ninja"] == [IN_COMBAT, IN_COMBAT, IN_COMBAT, HIDE_AND_STRIKE]
    assert ladder["thief"] == [BEFORE_COMBAT, IN_COMBAT, IN_COMBAT, HIDE_AND_STRIKE]
    assert ladder["monk"] == [IN_DARKNESS, BEFORE_COMBAT, IN_COMBAT, HIDE_AND_STRIKE]
    assert set(ladder["fighter"]) == {-1}


def test_hiding_before_a_fight_depends_on_tier_light_and_foes():
    def hidden(cls, foe="dummy", kinds=("monster",), **kw):
        n = 0
        for seed in range(40):
            ch = sneak(cls)
            foes = [MonsterTemplate.derive(foe, 1, kinds).spawn(random.Random(seed))]
            enc = Encounter(Party([ch]), [foes], seed=seed, **kw)
            assert ch.has(R.HIDDEN) == bool(enc.opening)
            n += ch.has(R.HIDDEN)
        return n

    assert hidden("monk") == 0 and hidden("monk", dark=True) > 5            # Basic: darkness only
    assert hidden("monk", kinds=("humanoid",), dark=True) == 0              # they carry torches
    assert hidden("thief") > 5 and hidden("thief", surprised=True) == 0
    ch = sneak("thief")
    assert not Encounter(Party([ch]), [[dummy()]], surprised=True).options(ch)["hide"]


def test_a_grandmaster_strikes_and_hides_in_one_move():
    ch, foe = sneak("ninja", 3, 12), dummy(1, 100_000)
    ch.skills["ninjutsu"] = 100
    enc = Encounter(Party([ch]), [[foe]], seed=1, surprised=True)
    kinds = {e.kind for _ in range(6) for e in enc.round({ch: Hide()})}
    assert {"hide", "hit"} <= kinds and enc.options(ch)["hide"]


def test_beasts_find_the_hidden_and_others_do_not():
    def noticed(kinds):
        ch = sneak("ninja")
        enc = Encounter(Party([ch]), [[MonsterTemplate.derive("x", 3, kinds, hp="9999").spawn(random.Random(1))]], seed=1)
        seen = 0
        for _ in range(80):
            ch.add_condition(R.HIDDEN, 4)
            ch.hp = ch.max_hp
            seen += any(e.kind == "noticed" for e in enc.round({ch: Defend()}))
        return seen
    assert noticed(("animal",)) > 5 and noticed(("slime",)) == 0


def test_the_killing_blow_opens_up_by_tier():
    ch = create_character("Tok", "human", "samurai", bonus=30, seed=3)
    ch.skills["kirijutsu"] = 25
    rows = []
    for tier in range(3):
        ch.tiers["kirijutsu"] = tier
        rows.append([ch.killing_blow(helpless=True) > 0, ch.killing_blow(hidden=True) > 0, ch.killing_blow() > 0])
    assert rows == [[True, False, False], [True, True, False], [True, True, True]]


def test_a_version_is_chosen_once_at_master():
    ch = create_character("Brenna", "dwarf", "fighter", seed=1)
    ch.skills["sword"] = 50
    assert not ch.branch_options("sword")
    with pytest.raises(ValueError):
        ch.choose_branch("cleaver")
    ch.tiers["sword"] = MASTER
    assert {b.key for b in ch.branch_options("sword")} == {"duelist", "cleaver"}
    ch.choose_branch("cleaver")
    assert ch.branch("sword") == "cleaver" and not ch.branch_options("sword")
    with pytest.raises(ValueError):
        ch.choose_branch("duelist")


def _swordsman(branch):
    ch = create_character("Brenna", "dwarf", "fighter", seed=1)
    ch.rise_to(8)
    ch.equip(ch.give("long_sword"))
    ch.stamina = ch.max_stamina = 10_000
    ch.hp = ch.max_hp = 10_000
    ch.skills["sword"], ch.tiers["sword"], ch.branches = 75, MASTER, {"sword": branch}
    return ch


def test_sword_versions():
    ch = _swordsman("duelist")
    foe = MonsterTemplate.derive("x", 8, hp="99999").spawn(random.Random(1))
    enc = Encounter(Party([ch]), [[foe]], seed=1)
    events = [e for _ in range(30) for e in enc.round({ch: Defend()})]
    assert any(e.kind == "riposte" for e in events) and foe.hp < foe.max_hp
    ch = _swordsman("cleaver")
    rats = [MonsterTemplate.derive("rat", 1, hp="1").spawn(random.Random(i)) for i in range(9)]
    events = Encounter(Party([ch]), [rats], seed=1).run().events
    assert any(e.kind == "cleave" for e in events)


def test_spell_versions():
    from worldgen.rpg import cast

    def mage(branch=None, cls="mage"):
        m = create_character("Sil", "elf", cls, bonus=30, seed=2)
        if branch:
            m.branches[BRANCH_BY_KEY[branch].skill] = branch
        return m

    def damage(caster, spell, power=2):
        total = 0
        for seed in range(200):
            foe = dummy(1, 9999)
            cast(caster, SPELL_BY_KEY[spell], power, [foe], random.Random(seed), free=True)
            total += foe.max_hp - foe.hp
        return total

    assert damage(mage("lance"), "energy_blast") > 1.2 * damage(mage(), "energy_blast")
    assert damage(mage("lance"), "fireball") == damage(mage(), "fireball")
    a, b = dummy(1, 9999), dummy(1, 9999)
    hero = mage("blast")
    hero.learn_spell("fireball", force=True)
    hero.level, hero.sp["fire"] = 9, [99, 99]
    hero.skills["oratory"] = hero.skills["fire_magic"] = 100
    enc = Encounter(Party([hero]), [[a], [b]], seed=1)
    enc.round({hero: Cast("fireball", 3, 0)})
    assert 0 < b.max_hp - b.hp < a.max_hp - a.hp
    priest, hurt = mage("mercy", "priest"), create_character("X", "human", "fighter", seed=1)
    hurt.max_hp, hurt.hp = 500, 1
    cast(priest, SPELL_BY_KEY["heal_wounds"], 4, [hurt], random.Random(1), free=True)
    healed, hurt.hp = hurt.hp - 1, 1
    cast(mage(cls="priest"), SPELL_BY_KEY["heal_wounds"], 4, [hurt], random.Random(1), free=True)
    assert healed == round((hurt.hp - 1) * 1.5)


# --------------------------------------------------------------------- dao
def test_dao_tables_are_consistent():
    for e in ELEMENTS:
        assert ELEMENT_BY_KEY[e.opposed].opposed == e.key and e.wound in R.AILMENTS
    every = [s for p in PATHS for s in p.skills]
    assert set(every) == set(SKILL_BY_KEY) - set(CRAFT_SKILLS) and len(every) == len(set(every)) + 1       # only air is on two paths
    for p in PATHS:
        assert all(p.key in PATH_BY_KEY[q].compatible for q in p.compatible)
    # nobody may bring both Shadow Arts and Vital Strike to the top by turning
    home = {s: p.key for p in PATHS for s in p.skills}
    assert home["kirijutsu"] not in PATH_BY_KEY[home["ninjutsu"]].compatible


def test_roots_of_the_older_peoples_lean():
    strong = [create_character(f"D{i}", "goblin", "fighter", seed=i).roots for i in range(80)]
    assert all(a != b for a, b in strong)
    assert sum(a in dao._PEOPLES["goblin"] for a, _ in strong) > 30 and len({a for a, _ in strong}) >= 5


def follower(element, path=None, level=8):
    ch = create_character("Brenna", "dwarf", "fighter", seed=1)
    ch.roots = ("metal", "wind")
    ch.highest_level = level
    ch.choose_element(element)
    if path:
        ch.choose_path(path)
    return ch


def test_an_element_gives_a_slight_bonus_and_the_strong_root_doubles_it():
    plain = create_character("Brenna", "dwarf", "fighter", seed=1)
    with pytest.raises(ValueError):
        plain.choose_element("fire")                            # not before level 4
    fire, metal = follower("fire"), follower("metal")
    assert fire.attr("str") == plain.attr("str") + 1 and fire.resist("fire") == plain.resist("fire") + 10
    assert metal.attr("str") == plain.attr("str") + 2 and metal.dao_mod("pierce") == 10
    assert fire.wound == R.AFRAID and plain.wound == R.WEAKENED


def test_the_element_colours_the_wound_of_a_boss():
    from worldgen.rpg.magic import grievous_wound
    boss = dummy(5, 1000, deathless=True)
    grievous_wound(boss, 10, follower("fire"), [], random.Random(1))
    assert boss.has(R.AFRAID) and not boss.has(R.WEAKENED)
    stubborn = dummy(5, 1000, deathless=True, immune=(R.AFRAID,))
    grievous_wound(stubborn, 10, follower("fire"), [], random.Random(1))
    assert stubborn.has(R.WEAKENED)


def test_turning_to_another_dao():
    ch = follower("metal", "blade")
    assert "wind" not in {e.key for e in ch.element_options()}          # the opposed element
    assert {p.key for p in ch.path_options()} == {"edge", "body"}
    ch.skill_points = 15
    with pytest.raises(ValueError):
        ch.choose_path("flame")
    ch.choose_path("body")
    assert ch.path == "body" and ch.skill_points == 5
    with pytest.raises(ValueError):
        ch.choose_element("fire")                                       # ten points for every turn


def test_path_skills_are_cheaper_and_grow_faster():
    a, b = follower("fire"), follower("fire", "blade")
    assert b.tier_price("sword") == 4 and a.tier_price("sword") == 5 == b.tier_price("bow")
    for ch in (a, b):
        ch.skills["sword"], ch.tiers["sword"] = 0, GRANDMASTER
        ch.use_skill("sword", random.Random(1), lessons=100)
    assert b.skill("sword") > a.skill("sword") + 3


# ----------------------------------------------------- legendary and divine
def legend(cls, path, element=None, **tiers):
    """A level 30 character of the path; ``tiers``: skill -> 4 (Legendary) or 5 (Divine)."""
    ch = create_character("Brenna", "human", cls, seed=1)
    ch.roots = ("light" if element != "light" else "fire", "wind" if element != "wind" else "water")
    ch.level = ch.highest_level = 30
    ch.path, ch.element = path, element
    for k, v in tiers.items():
        ch.skills[k], ch.tiers[k] = 100, v
    ch._refresh()
    ch.stamina, ch.hp, ch.max_hp = ch.max_stamina, 150, 150
    return ch


def test_only_path_skills_pass_grandmaster_and_only_after_a_trial():
    ch = legend("fighter", "blade", sword=GRANDMASTER, bow=GRANDMASTER, legerdemain=GRANDMASTER)
    ch.skill_points = 100
    assert ch.tier_obstacle("bow") == "not on this path" and ch.trial_open("bow") is None
    assert ch.next_tier("swimming").key == "expert" and set(LEGENDS) <= set(SKILL_BY_KEY)
    assert ch.next_tier("legerdemain") is None                          # no rule in the game to stretch
    assert ch.tier_obstacle("sword") == "needs a trial" and ch.trial_open("sword").key == "legendary"
    ch.insights.add("legendary:sword")
    assert ch.open_tier("sword").key == "legendary" and ch.legend("sword") == 1 and ch.skill_points == 76
    assert ch.trial_open("sword").key == "divine"
    ch.insights.add("divine:sword")
    ch.open_tier("sword")
    assert ch.legend("sword") == 2 and ch.next_tier("sword") is None and ch.skill_ceiling("sword") == 100


def test_seasoned_characters_reach_the_top_of_their_path():
    ch = create_character("Brenna", "dwarf", "fighter", seed=3)
    ch.rise_to(34)
    top = {s for s in ch.skills if ch.legend(s)}
    assert top and top <= set(PATH_BY_KEY[ch.path].skills)


def test_legendary_weapons_shields_and_strikes():
    plain, up = legend("fighter", "blade", sword=GRANDMASTER), legend("fighter", "blade", sword=DIVINE, power_strike=DIVINE, shield=DIVINE)
    for ch in (plain, up):
        ch.equipment["weapon"] = ITEM_BY_KEY["long_sword"]
        ch.equipment["offhand"] = next(i for i in ITEM_BY_KEY.values() if i.kind == "shield")
    assert up.attack_profiles()[0].swings == plain.attack_profiles()[0].swings + 1
    assert up.armor_class() <= plain.armor_class() - 4
    foe = dummy(30, 10 ** 6, ac=-10)
    enc = Encounter([up], [[foe]], seed=1)
    assert enc.penetrate_chance(up, foe, up.attack_profiles()[0]) == 100
    enc.round({up: Attack(0, mode="swing")})
    assert {e.amount for e in enc.events if e.kind == "hit" and e.actor is up} == {up.attack_profiles()[0].dice.maximum}


def test_divine_kirijutsu_ends_a_boss_that_is_nearly_beaten(monkeypatch):
    def fight(tier, hp, **kw):
        ch = legend("ninja", "edge", kirijutsu=tier)
        monkeypatch.setattr(type(ch), "killing_blow", lambda self, *a: 300)
        monkeypatch.setattr(Encounter, "to_hit_chance", lambda *a: 100)
        boss = dummy(5, 10000, **kw)
        boss.hp = hp
        enc = Encounter([ch], [[boss]], seed=1, surprised=True)
        enc.round({ch: Attack(0)})
        return boss
    assert fight(DIVINE, 10000, deathless=True).alive and not fight(DIVINE, 2000, deathless=True).alive
    assert fight(LEGENDARY, 2000, deathless=True).alive
    assert fight(GRANDMASTER, 10000, crit_immune=True).alive and not fight(LEGENDARY, 10000, crit_immune=True).alive


def test_a_legend_of_ninjutsu_ambushes_and_stays_hidden():
    ch = legend("ninja", "shadow", "shadow", ninjutsu=DIVINE)
    assert ch.higher_dao == "night" and ch.stealth == HIDE_AND_STRIKE
    foe = dummy(10, 10 ** 6)
    enc = Encounter([ch], [[foe]], seed=2)
    assert any(e.kind == "ambush" for e in enc.opening)
    assert not any(e.actor is foe for e in enc.round({ch: Attack(0)}))
    assert any(e.actor is foe for e in enc.round({ch: Attack(0)}))
    assert not Encounter([ch], [[dummy(10)]], seed=2, surprised=True).ambushed
    stayed = 0
    for i in range(60):
        enc = Encounter([ch], [[dummy(10, 10 ** 6)]], seed=i)
        if ch.has(R.HIDDEN):
            enc._attack(ch, Attack(0))
            stayed += ch.has(R.HIDDEN)
        ch.cure(R.HIDDEN)
        ch.stamina = ch.max_stamina
    assert 30 <= stayed <= 57


def test_legendary_words_books_and_items():
    from worldgen.rpg.magic import fizzle_chance, item_power, play_chance, read_chance, resist_chance
    word = get_spell("fireball")
    a, b = legend("mage", "flame", fire_magic=GRANDMASTER), legend("mage", "flame", "fire", fire_magic=DIVINE, scribe=DIVINE)
    foe = dummy(30, 1000)
    assert resist_chance(foe, b, word, 1) < resist_chance(foe, a, word, 1)
    assert b.higher_dao == "sun" and a.higher_dao is None
    scroll = next(i for i in ITEM_BY_KEY.values() if i.kind == "scroll" and i.power < 5)
    assert read_chance(b, word) == 100 and item_power(b, scroll) == scroll.power + 2 and item_power(a, scroll) == scroll.power
    priest = legend("priest", "heaven", "light", oratory=DIVINE)
    assert fizzle_chance(priest, get_spell("heal_wounds"), 7) == 0 and priest.higher_dao == "dawn"
    priest.conditions[R.BLINDED] = Condition(5)
    cast(priest, get_spell("heal_wounds"), 1, [priest], random.Random(1), free=True)
    assert not priest.has(R.BLINDED)
    assert play_chance(legend("bard", "mind", music=LEGENDARY)) == 100


def test_higher_daos_of_body_mind_and_blade():
    monk = legend("monk", "body", "earth", hands_feet=LEGENDARY)
    assert monk.higher_dao == "mountain" and not monk.add_condition(R.PARALYZED, 3) and monk.add_condition(R.BLINDED, 3)
    psi = legend("psionic", "mind", "water", mind_control=DIVINE)
    assert not psi.add_condition(R.ASLEEP, 3) and psi.add_condition(R.PARALYZED, 3)
    sharp, dull = legend("fighter", "blade", "metal", sword=LEGENDARY), legend("fighter", "blade", "wind", sword=LEGENDARY)
    for ch in (sharp, dull):
        ch.equipment["weapon"] = ITEM_BY_KEY["long_sword"]
    foe = dummy(20, 100, ac=-10)
    enc = Encounter([sharp, dull], [[foe]], seed=1)
    chances = [enc.penetrate_chance(c, foe, c.attack_profiles()[0]) for c in (sharp, dull)]
    assert chances[0] > chances[1] + sharp.dao_mod("pierce")
    sharp.element = "wind"
    assert sharp.higher_dao is None


def test_storm_and_silent_lightning():
    archer = legend("ranger", "wind", "wind", bow=LEGENDARY)
    archer.equipment["weapon"] = next(i for i in ITEM_BY_KEY.values() if i.ammo == "arrow")
    archer.ammo = {next(k for k, i in ITEM_BY_KEY.items() if i.kind == "ammo" and i.ammo == "arrow"): 50}
    enc = Encounter([archer], [[dummy(5, 10 ** 6), dummy(5, 10 ** 6)]], seed=1)
    assert sum(e.kind == "volley" for e in enc.round({archer: Attack(0)})) == 1
    swift = legend("ninja", "edge", "lightning", snake_speed=LEGENDARY)
    for seed in range(12):
        enc = Encounter([swift], [[dummy(50)]], seed=seed, surprised=True)
        assert next(e for e in enc.round({swift: Attack(0)}) if e.actor).actor is swift


# ----------------------------------------------------------- spell families
def test_each_family_has_its_own_tier():
    from worldgen.rpg.skills import FAMILIES
    mage = create_character("Sil", "elf", "mage", seed=2)
    assert mage.families == FAMILIES
    mage.skills.update({f: 10 for f in FAMILIES}, fire_magic=25)
    mage.highest_level, mage.skill_points = 3, 10
    assert mage.tier_price("fire_magic") == 3 and mage.tier_price("oratory") == 5        # families cost half
    mage.open_tier("fire_magic")
    assert mage.skill_ceiling("fire_magic") == 50 and mage.skill_ceiling("water_magic") == 25
    with pytest.raises(ValueError):
        mage.open_tier("water_magic")


def test_casting_practises_only_the_family_of_the_spell():
    mage = create_character("Sil", "elf", "mage", seed=2)
    mage.sp["fire"] = [500, 500]
    before = dict(mage.skills)
    enc = Encounter([mage], [[dummy(1, 10 ** 6)]], seed=1)
    for _ in range(40):
        mage.stamina = mage.max_stamina
        cast(mage, SPELL_BY_KEY["energy_blast"], 1, enc.monsters.standing, random.Random(mage.sp["fire"][0]), encounter=enc)
    assert mage.skill("fire_magic") > before["fire_magic"]
    assert all(mage.skill(f) == before[f] for f in ("water_magic", "air_magic", "mental_magic", "divine_magic"))


def test_no_family_is_ever_out_of_reach():
    """The first spell of a family opens a level late at worst, so a caster can begin to practise it."""
    for cls, family in (("priest", "fire_magic"), ("mage", "air_magic"), ("alchemist", "fire_magic"), ("psionic", "divine_magic")):
        ch = create_character("C", "human", cls, bonus=30, seed=1)
        ch.skills[ch.cls.primary[2]] = 98
        found = [s for s in ch.learnable_spells() if s.family == family]
        assert found and max(s.level for s in found) in (3, 4, 5)           # two levels behind the best
        assert max(s.level for s in ch.learnable_spells()) == 7


def test_an_alchemist_mixes_and_never_misspeaks():
    alchemist, mage = create_character("A", "human", "alchemist", bonus=30, seed=1), create_character("M", "human", "mage", bonus=30, seed=1)
    assert alchemist.mixes(SPELL_BY_KEY["heal_wounds"]) and not alchemist.mixes(SPELL_BY_KEY["fireball"])
    assert not mage.mixes(SPELL_BY_KEY["stink_bomb"])
    from worldgen.rpg.magic import fizzle_chance
    assert fizzle_chance(alchemist, SPELL_BY_KEY["stink_bomb"], 7) == 0 < fizzle_chance(mage, SPELL_BY_KEY["stink_bomb"], 7)


def test_spellbook_skills_of_old_saves_become_families():
    ch = create_character("B", "human", "priest", bonus=30, seed=1)
    ch.skills = {"theology": 80, "oratory": 30}
    ch.tiers, ch.branches, ch.insights = {"theology": GRANDMASTER}, {"theology": "mercy"}, {"legendary:theology"}
    ch.adopt_families()
    assert ch.skill("divine_magic") == ch.skill("fire_magic") == 80 and "theology" not in ch.skills
    assert ch.skill_tier("divine_magic") == GRANDMASTER and "legendary:divine_magic" in ch.insights
    assert {b.key for b in ch.branch_options("divine_magic")} == {"mercy", "wrath"} and not ch.branches


def test_versions_of_the_new_families():
    foe = dummy(1, 10 ** 5)
    mage = create_character("Sil", "elf", "mage", bonus=30, seed=2)
    mage.branches = {"water_magic": "frost", "earth_magic": "ramparts"}
    for i in range(30):
        cast(mage, SPELL_BY_KEY["chilling_touch"], 1, [foe], random.Random(i), free=True)
    assert foe.has(R.SLOWED)
    cast(mage, SPELL_BY_KEY["armor_shield"], 2, [mage], random.Random(1), free=True)
    assert mage.strength("armored") == 3


# ----------------------------------------------------- practice and the party
def test_a_fast_learner_is_measured_by_the_party():
    ahead, friend = create_character("A", "human", "thief", bonus=30, seed=1), create_character("B", "human", "ranger", bonus=30, seed=1)
    ahead.level, friend.level = 20, 10
    foe, weak = dummy(13), dummy(12)
    alone, together = Encounter([ahead], [[foe]], seed=1), Encounter([ahead, friend], [[foe, weak]], seed=1)
    assert not alone.is_worthy(ahead, foe) and together.is_worthy(ahead, foe) and not together.is_worthy(ahead, weak)
    assert together.is_worthy(friend, dummy(8)) and not together.is_worthy(friend, dummy(7))    # below the average: the own level


# --------------------------------------------------------------- higher daos
def test_every_path_leads_to_three_higher_daos():
    from collections import Counter
    from worldgen.rpg.branches import BRANCHES
    assert Counter(h.path for h in HIGHER_DAOS) == {p.key: 3 for p in PATHS}
    assert len({(h.element, h.path) for h in HIGHER_DAOS}) == len({h.key for h in HIGHER_DAOS}) == 27
    assert {h.element for h in HIGHER_DAOS} == set(ELEMENT_BY_KEY)
    for h in HIGHER_DAOS:
        assert set(h.families) <= set(PATH_BY_KEY[h.path].skills)       # it strengthens what the path is about
    fighter = create_character("F", "human", "fighter", seed=1)
    assert "white_flame" not in {h.key for h in fighter.higher_options("lightning")}
    assert {h.key for h in fighter.higher_options("metal")} >= {"sharpness", "severance"}


def test_plain_higher_daos_change_the_numbers():
    def gain(cls, path, element, read, **tiers):
        ch = legend(cls, path, element, **tiers)
        with_it = read(ch)
        ch.tiers = {k: GRANDMASTER for k in ch.tiers}
        return with_it - read(ch)
    assert gain("fighter", "blade", "earth", lambda c: c.dao_mod("guard"), shield=LEGENDARY) == 4
    assert gain("fighter", "blade", "fire", lambda c: c.dao_mod("damage"), shield=LEGENDARY) == 20
    assert gain("ninja", "edge", "metal", lambda c: c.dao_mod("crit"), wand_dagger=LEGENDARY) == 4
    assert gain("thief", "shadow", "wind", lambda c: -c.armor_class(), throwing=LEGENDARY) == 4
    assert gain("monk", "body", "water", lambda c: c.regen(), reflexion=LEGENDARY) == 4
    assert gain("monk", "body", "wind", lambda c: c.attack_profiles()[0].swings, reflexion=LEGENDARY) == 1
    assert gain("priest", "heaven", "water", lambda c: c.spell_mods(get_spell("heal_wounds")).get("heal", 1), oratory=LEGENDARY) \
        == pytest.approx(0.4)
    mage = legend("mage", "flame", "wind", fire_magic=LEGENDARY)
    assert mage.spell_mods(get_spell("fireball")) == {"splash": 0.75} and not mage.spell_mods(get_spell("iceball"))


def test_a_higher_dao_leaves_its_mark_on_the_foe():
    ch = legend("thief", "shadow", "water", ninjutsu=LEGENDARY)
    ch.equipment["weapon"] = ITEM_BY_KEY["dagger"]
    foe = dummy(20, 10 ** 6)
    enc = Encounter([ch], [[foe]], seed=1)
    for _ in range(12):
        ch.hp, ch.stamina = ch.max_hp, ch.max_stamina
        enc.round({ch: Attack(0)})
    assert foe.has(R.POISONED) or any(e.detail == R.POISONED for e in enc.events)


def test_spell_modifiers_add_up():
    from worldgen.rpg.dao import merge_mods
    assert merge_mods({"damage": 1.2, "splash": 0.5, "turns": 1}, {"damage": 1.25, "splash": 0.75, "turns": 2, "cloud": 3}) \
        == {"damage": 1.5, "splash": 0.75, "turns": 3, "cloud": 3}


@pytest.mark.parametrize("size", [1, 2, 3, 6])
def test_experience_is_shared_by_the_party(size):
    """The same fight brings each of a small party more, and nothing goes to the fallen."""
    def fight(fallen=0):
        party = create_party([("ABCDEF"[i], "dwarf", "fighter") for i in range(size + fallen)], seed=4)
        for m in party.members:
            m.max_hp = m.hp = 500
        for m in party.members[size:]:
            m.die()
        rat = MonsterTemplate.derive("rat", 1, xp=600, hp="1")
        return party, Encounter(party, [rat.spawn_group(random.Random(1), 1)], seed=2).run()
    party, result = fight()
    assert result.winner == "party" and [m.xp for m in party.members] == [600 // size] * size
    if size == 3:
        party, result = fight(fallen=2)
        assert [m.xp for m in party.members] == [200, 200, 200, 0, 0]


def test_a_pair_rises_faster_than_six():
    pool = [c for c in fauna.FAUNA if not c.benign and c.level == 1]
    def fights(specs):
        total = 0
        for trial in range(8):
            party = create_party(specs, seed=trial)
            rng = py_rng("pace", len(specs), trial)
            while min(m.level for m in party.members) < 2:
                for m in party.members:
                    m.revive(1) if not m.alive else None
                    m.rest()
                    m.hp = m.max_hp
                c = rng.choice(pool)
                encounter_from_creatures(party, [(c, rng.randint(c.group[0], min(c.group[1], 6)))], seed=rng.randrange(10 ** 9)).run()
                total += 1
        return total / 8
    assert fights([PARTY[0], PARTY[4]]) < 0.6 * fights(PARTY)


def test_a_frightened_boss_stays_and_is_not_taken_for_dead():
    """A boss that ran away counted as slain, without experience or hoard."""
    for deathless in (True, False):
        ran = 0
        for seed in range(12):
            foe = dummy(5, 1000, deathless=deathless)
            foe.add_condition(R.AFRAID, 30)
            enc = Encounter(party_at(5, specs=PARTY[:1]), [foe], seed=seed)
            for _ in range(12):
                if enc.winner is None:
                    enc.round({enc.members[0]: Defend()})
            ran += foe.fled
        assert (ran == 0) if deathless else ran > 0


def test_monsters_turned_to_stone_count_as_beaten_and_bosses_do_not_turn():
    from worldgen.rpg.magic import inflict
    boss, foe, ev = dummy(5, 1000, deathless=True), dummy(5, 1000), []
    assert not inflict(boss, R.STONED, 1, 9, None, ev) and inflict(foe, R.STONED, 1, 9, None, ev)
    enc = Encounter(party_at(5, specs=PARTY[:1]), [foe], seed=1)
    enc.round({enc.members[0]: Defend()})
    assert enc.winner == "party" and enc.result.xp_each > 0 and not foe.alive
