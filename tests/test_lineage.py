"""Peoples, ancestries, bloodlines and body techniques."""
import random

import pytest

from worldgen import rpg
from worldgen.rpg import BLOOD_BY_KEY, BLOODLINES, TECHNIQUES, Attack, Defend, Encounter, MonsterTemplate, create_character, create_party
from worldgen.rpg import combat, lineage
from worldgen.rpg import rules as R
from worldgen.rpg.magic import apply_damage, use_item_outside_combat


def dummy(level=1, hp=100_000, **kw):
    kw.setdefault("attacks", [dict(name="tap", damage="1")])
    return MonsterTemplate.derive("dummy", level, kw.pop("kinds", ("monster",)), hp=f"{hp}", **kw).spawn(random.Random(1))


def hero(race, cls="fighter", stage=None, level=20, **kw):
    ch = create_character("Ling", race, cls, seed=1, bonus=25, **kw)
    ch.level = ch.highest_level = level
    ch.hp = ch.max_hp = 10_000
    ch.stamina = ch.max_stamina = 100_000
    ch.element = None
    if stage is not None:
        ch.blood_stage = stage
        ch._refresh()
    return ch


# ------------------------------------------------------------------- birth
def test_peoples_bring_what_the_design_says():
    human = rpg.starting_attributes("human")
    assert human == dict(str=9, int=8, pie=8, vit=9, dex=9, spd=8, per=8)
    diff = lambda race: {a: v - human[a] for a, v in rpg.starting_attributes(race).items() if v != human[a]}        # noqa: E731
    assert diff("dwarf") == dict(str=2, vit=2, dex=-2, spd=-2) and diff("half_elf") == dict(int=1, pie=1, str=-1, vit=-1)
    assert diff("yao:tiger") == {"str": 3, "spd": 3, "int": -3, "per": -3} and diff("half_yao:tiger") == {"str": 1, "spd": 1, "int": -1, "per": -1}
    assert len(BLOODLINES) == 12 and len({b.gift for b in BLOOD_BY_KEY.values()}) == 14
    for a in human:                                              # no attribute is favoured much
        assert 3 <= sum(a in b.up for b in BLOODLINES) <= 4 and 2 <= sum(a in b.down for b in BLOODLINES) <= 4
    assert create_character("D", "dwarf", "fighter").sight == "dark" and create_character("E", "half_elf", "mage").sight == "night"
    assert create_character("H", "human", "mage").sight == "day"
    with pytest.raises(ValueError):
        create_character("X", "yao:unicorn", "mage")
    with pytest.raises(ValueError):
        create_character("X", "yao:stone", "mage")               # an ancestry is no bloodline
    with pytest.raises(ValueError):
        create_character("X", "dwarf", "mage", element="fire")


def test_blood_closes_elements_and_humans_may_follow_all():
    def count(race, **kw):
        ch = hero(race, **kw)
        return len(ch.element_options())
    assert count("human") == count("half_dwarf") == count("half_yao:fox") == 8
    assert count("dwarf") == count("elf") == 6 and all(count(f"yao:{b.key}") == 7 for b in BLOODLINES)
    dwarf = hero("dwarf", element="metal")
    assert dwarf.roots[0] == "metal" and dwarf.closed_elements == ("wind", "lightning")
    with pytest.raises(ValueError):
        dwarf.choose_element("wind")
    # the halves learn slowly there, and their own element is double only once the blood is awake
    half = hero("half_yao:dragon")
    half.choose_element("lightning")
    single = half.dao_mod("spd")
    half.blood_stage = 1
    assert half.dao_mod("spd") == 2 * single > 0
    human = hero("human")
    human.choose_element("lightning")
    assert human.dao_mod("spd") == single
    for p in rpg.PATHS:                                          # every path leads somewhere for everybody
        for race in ("dwarf", "elf", *(f"yao:{b.key}" for b in BLOODLINES)):
            shut = hero(race).closed_elements
            assert any(h.path == p.key and h.element not in shut for h in rpg.HIGHER_DAOS), (race, p.key)


def test_only_humans_and_halves_learn_more_and_train_techniques():
    def points(race):
        ch = create_character("A", race, "fighter", seed=1, bonus=25)
        ch.xp = ch.xp_next
        ch.level_up(random.Random(1), auto_train=False)
        return ch.skill_points
    assert points("human") == points("half_dwarf") == points("half_yao:ape") == points("dwarf") + 1 == points("yao:ape") + 1
    assert create_character("A", "human", "fighter", technique="jade_bones").techniques == {"jade_bones": 1}
    assert create_character("A", "half_elf", "mage").techniques and not create_character("A", "elf", "mage").techniques


# ------------------------------------------------------------------ growth
def test_a_full_blood_grows_by_essence_and_by_the_trial():
    ch = hero("yao:fox", level=19)
    ch.skill_points = 100
    assert ch.body_obstacle() == "needs level 20"
    ch.highest_level = 20
    assert "Bright Dust" in ch.body_obstacle()
    friend = hero("human")
    friend.give("bright_dust", 9)
    assert ch.body_obstacle([ch, friend]) is None
    ch.train_body("blood", [ch, friend])
    assert ch.blood_stage == lineage.PURE and ch.skill_points == 80 and friend.count("bright_dust") == 4
    ch.highest_level = 40
    assert ch.body_obstacle() == "needs the trial of the ancestor" and ch.seeks_ancestor
    ch.insights.add(lineage.ANCESTOR)
    ch.train_body("blood")
    assert ch.blood_stage == lineage.ANCESTRAL and ch.skill_points == 50 and not ch.body_options() and not ch.seeks_ancestor
    assert ch.resist("mental") - hero("human", level=ch.level).resist("mental") == 30


def test_halves_wake_their_blood_and_humans_choose():
    half = hero("half_dwarf", "fighter", technique="iron_skin")
    assert half.body_mod("physical") == 5 + 5 and not half.gift("stone")
    half.skill_points = 50
    half.train_body("blood")
    assert half.body_mod("physical") == 10 + 5 and half.gift("stone") == 1 and half.body_mod("poison") == 50
    human = hero("human", technique="jade_bones")
    human.skill_points = 100
    keys = {o["key"] for o in human.body_options()}
    assert keys == {t.key for t in TECHNIQUES}
    before, human.body_hp = human.max_hp, 0
    human.train_body("jade_bones")
    assert human.techniques == {"jade_bones": 2} and human.max_hp == before * 11 // 10
    human.highest_level = 40
    human.train_body("still_heart")
    assert human.techniques == {"jade_bones": 2, "still_heart": 1} and human.body_mod("resist_mental") == 10
    with pytest.raises(ValueError):
        human.train_body("still_heart")


def test_shares_of_hit_points_and_mana_follow_the_levels():
    plain, bones = (create_character("A", "human", "fighter", seed=1, technique=t) for t in ("iron_skin", "jade_bones"))
    plain.rise_to(15, random.Random(1)), bones.rise_to(15, random.Random(1))
    own = bones.max_hp - bones.body_hp
    assert own == plain.max_hp and bones.body_hp == own * 5 // 100
    mage = create_character("A", "human", "mage", seed=1, technique="open_meridians")
    mage.rise_to(12, random.Random(1))
    for realm, (_, top) in mage.sp.items():
        assert mage.body_sp[realm] == (top - mage.body_sp[realm]) * 10 // 100


def test_experienced_characters_have_grown():
    for race in ("human", "dwarf", "half_elf", "yao:wolf"):
        ch = create_character("A", race, "fighter", seed=2, bonus=20)
        ch.rise_to(48, random.Random(1))
        assert ch.body_steps == 3, race
        assert ch.blood_stage == {"human": 0, "half_elf": 2}.get(race, 3)


def test_the_heart_blood_of_a_beast_gives_a_human_a_bloodline():
    human, elf = hero("human", level=39), hero("elf", level=45)
    for ch in (human, elf):
        ch.give("heart_blood_phoenix")
        with pytest.raises(ValueError):
            use_item_outside_combat(ch, "heart_blood_phoenix")
        assert ch.count("heart_blood_phoenix") == 1              # refused, not wasted
    human.highest_level = 40
    use_item_outside_combat(human, "heart_blood_phoenix")
    assert human.blood == "phoenix" and human.blood_stage == 1 and human.gift("rebirth") == 1 and not human.count("heart_blood_phoenix")
    assert not human.closed_elements and len(human.element_options()) == 8 and human.strong_root == "fire" and human.sight == "day"
    assert all(o["key"] != "blood" for o in human.body_options())
    human.sheet()


def test_only_great_bosses_leave_heart_blood():
    from worldgen.rpg.loot import roll_loot
    def found(**kw):
        return any(it.kind == "treasure" for i in range(200) for it, _ in roll_loot([dummy(**kw)], random.Random(i)).items)
    assert found(level=42, deathless=True) and not found(level=42) and not found(level=38, deathless=True)


# ------------------------------------------------------------------- gifts
def blows(target, n=300, **kw):
    """Mean damage of the blows of a giant that hit ``target``."""
    foe = dummy(20, attacks=[dict(name="fist", damage="40")], **kw)
    fight = Encounter(rpg.Party([target]), [[foe]], seed=3)
    hits = [fight._blow(foe, target, 40) for _ in range(n)]
    return sum(hits) / n


def test_blows_are_weaker_on_stone_shell_and_iron():
    assert blows(hero("human", technique="still_heart")) == 40
    assert abs(blows(hero("human", technique="iron_skin")) - 38) < 0.2
    assert abs(blows(hero("dwarf")) - 36) < 0.2
    assert abs(blows(hero("yao:tortoise", stage=3)) - 28) < 0.2
    dwarf = hero("dwarf")
    dwarf.hp = dwarf.max_hp // 2 - 10
    assert abs(blows(dwarf) - 18) < 0.2 and dwarf.has("stone_shape")


def test_a_phoenix_rises_once_a_fight():
    ch, ev = hero("yao:phoenix", stage=2), []
    fight = Encounter(rpg.Party([ch]), [[dummy()]], seed=1)
    apply_damage(ch, 99_999, None, ev, fight.rng)
    assert ch.alive and ch.hp == ch.max_hp * 33 // 100
    apply_damage(ch, 99_999, None, ev, fight.rng)
    assert not ch.alive


def test_a_dragon_breathes_and_takes_its_shape():
    ch = hero("yao:dragon", stage=3)
    foes = [dummy(20) for _ in range(3)]
    fight = Encounter(rpg.Party([ch]), [foes], seed=1)
    assert fight.options(ch)["breathe"]
    ev = fight.round({ch: combat.Breathe(0)})
    assert sum(e.kind == "hit" and e.actor is ch for e in ev) == 3 and ch.has("beast_shape")
    fight.round({ch: combat.Breathe(0)}), fight.round({ch: combat.Breathe(0)})
    assert any(f.has(R.SLOWED) for f in foes)
    assert fight._blow(ch, foes[0], 100) == 125


def test_the_other_gifts_show_in_a_fight():
    def fight(race, rounds=60, mate=None, stage=3, foe=None, cls="fighter"):
        ch = hero(race, cls, stage=stage)
        party = [ch] + ([mate] if mate else [])
        foe = foe or dummy(20)
        enc = Encounter(rpg.Party(party), [[foe]], seed=2)
        seen = []
        for _ in range(rounds):
            seen += enc.round({m: Attack(foe) for m in party})
            if enc.winner:
                break
        return ch, foe, seen
    _, foe, seen = fight("yao:serpent")
    assert any(e.detail == R.POISONED for e in seen)
    assert not hero("yao:serpent").add_condition(R.POISONED, 5)
    assert any(e.kind == "fury" for e in fight("yao:ape")[2])
    assert any(e.detail == "image" for e in fight("yao:fox")[2])
    assert any(e.kind == "condition" and e.detail == R.BLINDED for e in fight("yao:crow")[2])
    assert any(e.detail == "sunlight" for e in fight("yao:crow", foe=dummy(20, kinds=("undead",)))[2])
    assert any(e.kind == "critical" for e in fight("yao:tiger", 300)[2])
    mate = hero("human")
    mate.hp = 100
    fight("yao:qilin", 10, mate)
    assert mate.hp > 100 - 60 and "flying" in hero("yao:peng").abilities and not hero("yao:peng").can_use(next(i for i in rpg.ITEMS if i.armor == "plate"))
    wolf = hero("yao:wolf", stage=3)
    enc = Encounter(rpg.Party([wolf, mate]), [[foe]], seed=2)
    alone = enc._blow(wolf, foe, 100)
    enc._blow(mate, foe, 1)
    assert alone == 100 and enc._blow(wolf, foe, 100) == 140
    crane = hero("yao:crane", "mage")
    realm = max(crane.sp, key=lambda r: crane.sp[r][1])
    crane.sp[realm] = [0, 50]
    enc = Encounter(rpg.Party([crane]), [[dummy()]], seed=2)
    for _ in range(20):
        enc.round({crane: Defend()})
    assert crane.sp[realm][0] > 2
    elf = hero("elf")
    elf.hp = 1
    assert elf.regen() >= 2


# -------------------------------------------------------------- old saves
def test_characters_of_old_saves_stay_as_they_were():
    from gameui.save import _character, _revive_character
    ch = create_character("Old", "dracon", "fighter", seed=1)
    d = _character(ch)
    new = ("old_people", "blood", "blood_stage", "techniques", "body_steps", "body_hp", "body_sp")
    old = {k: v for k, v in d.items() if k not in new} | {"race": "elf"}
    back = _revive_character(old)
    assert back.old_people and back.blood is None and not back.body_options() and not back.closed_elements
    assert back.resist("mental") >= 20 and back.people is None and back.strong_root == back.roots[0]
    back.sheet(), back.rise_to(5)
    for race in ("yao:fox", "human", "half_dwarf"):               # and new ones come back whole
        ch = create_character("New", race, "mage", seed=1, bonus=25)
        ch.rise_to(24)
        again = _revive_character(_character(ch))
        assert again.sheet() == ch.sheet() and not again.old_people


def test_party_specs_name_the_blood():
    party = create_party([("A", "yao:tiger", "fighter"), ("B", "half_yao", "mage")], seed=1)
    assert party.members[0].blood == "tiger" and party.members[1].blood in BLOOD_BY_KEY


# --------------------------------------------------------- sight in the dark
def _night(races, dark, lit=False, kinds=("animal",), seed=1):
    party = rpg.Party([hero(r) for r in races])
    party.lit = lit
    return Encounter(party, [[dummy(kinds=kinds, level=30, ac=0)]], seed=seed, dark=dark)


@pytest.mark.parametrize("race,moon,total", [("human", 10, 25), ("elf", 0, 25), ("half_elf", 0, 25), ("dwarf", 0, 0), ("half_dwarf", 0, 0)])
def test_without_a_light_the_eyes_of_the_people_count(race, moon, total):
    def hit(dark, **kw):
        enc = _night([race], dark, **kw)
        me = enc.members[0]
        return enc.to_hit_chance(me, enc.monsters.actors[0], me.attack_profiles()[0])
    day = hit(0)
    assert 30 < day < 90                                         # away from floor and ceiling
    assert (day - hit(1), day - hit(2)) == (moon, total)
    assert hit(2, lit=True) == day == hit(2, kinds=("humanoid",))          # their own torches, or those of the foes


def test_a_party_that_sees_in_the_dark_may_surprise_others():
    share = lambda races, dark, **kw: sum(_night(races, dark, seed=s, **kw).ambushed for s in range(200)) / 200      # noqa: E731
    assert 0.2 < share(["dwarf", "half_dwarf"], 2, kinds=("monster",)) < 0.4
    assert 0.07 < share(["dwarf"], 2) < 0.23                     # animals smell them
    assert share(["dwarf", "human"], 2) == share(["elf"], 2) == share(["dwarf"], 2, lit=True) == share(["dwarf"], 0) == 0
    assert share(["elf", "dwarf"], 1, kinds=("monster",)) > 0.2
