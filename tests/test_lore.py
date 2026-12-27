"""The names of the eastern world: complete, unambiguous, and without effect on worlds and games made before them."""
import re

from gameui.combat import Battle
from gameui.save import config_of
from worldgen import WorldConfig, generate_world, rpg
from worldgen.data.aspects import BY_ASPECT, STEEPED, aspect_of
from worldgen.data.fauna import BY_KEY as FAUNA_BY_KEY, FAUNA
from worldgen.data.lore import CREATURES, OLDER_FOLK, PEOPLES, about, called, folk
from worldgen.data.races import RACES, REALM_FOUNDERS, RETIRED
from worldgen.language import EASTERN, PHONOLOGIES, Language
from worldgen.model import Creature
from worldgen.rpg.monsters import MonsterTemplate, varied
from worldgen.words import a, plural

OLD = re.compile(r"T'Rang|Umpani|Rattkin|\bMunk|\bGorn\b|\bDane\b|Helazoid|Trynnie|Rapax|Felpurr|Rawulf|\bMook|Dracon\b|Faerie|Hobbit|Gnome|"
                 r"\boni\b|kappa|tengu|yokai|nue\b|onibi|yuki|jorogumo|omukade|kamaitachi|enenra|raiju|umibozu|"
                 r"Savant|Rynjin|Bleeb|Crocosaur|Hogar|\bFlack|Murphy|Creeping Coin|Mana\b", re.I)


def test_every_name_belongs_to_a_creature_and_only_one():
    keys = {c.key for c in FAUNA}
    assert set(CREATURES) <= keys
    names = [called(k) for k in keys]
    assert len(set(names)) == len(names)
    assert set(PEOPLES) == {r.key for r in RACES if not r.key.startswith("ancient")} & set(PEOPLES)
    assert {r.key for r in rpg.races.PLAYABLE} <= set(PEOPLES) if hasattr(rpg.races.PLAYABLE[0], "key") else set(rpg.races.PLAYABLE) <= set(PEOPLES)


def test_nothing_from_wizardry_is_left_to_read():
    texts = [called(c.key) for c in FAUNA] + [about(c.key) for c in FAUNA] + [t for k, (n, t) in PEOPLES.items() if k in rpg.PLAYABLE]
    texts += [f"{i.name} {i.description}" for i in rpg.ITEMS] + [s.name for s in rpg.SPELLS]
    found = [t for t in texts if OLD.search(t)]
    assert not found


def test_names_read_well_in_a_sentence():
    assert called("orc") == "horned yaoguai" and called("wolf") == "wolf" and called("giant_rat") == "giant rat"
    assert plural("horned yaoguai") == "horned yaoguai" and plural("jiangshi") == "jiangshi" and plural("wolf") == "wolves"
    assert folk("dane") == "fox yao" and a(called("orc")) == "a horned yaoguai"
    assert about("orc") and not about("wolf")


def test_spells_and_items_keep_their_keys():
    assert rpg.SPELL_BY_KEY["fireball"].name == "Fire Crow" and rpg.SPELL_BY_KEY["heal_wounds"].name == "Heal Wounds"
    assert rpg.ITEM_BY_KEY["heal_potion"].name == "Lesser Healing Pill"
    for names in ([s.name for s in rpg.SPELLS], [i.name for i in rpg.ITEMS]):
        assert len(set(names)) == len(names)


def test_realm_titles():
    assert [rpg.realm_title(n) for n in (1, 9, 10, 25, 50)] == [
        "Qi Refining, early stage", "Qi Refining, late stage", "Foundation Establishment, early stage",
        "Golden Core, middle stage", "Ascension"]


def test_older_worlds_keep_the_names_of_their_places():
    """Saved games know a place by its name: without ``eastern`` the old sounds are used, and the history is the same either way."""
    old, new = (generate_world(WorldConfig.preset("pocket", seed=7, eastern=e)) for e in (False, True))
    assert Language(7, "human", eastern=False).phon is PHONOLOGIES["human"] and Language(7, "human").phon is EASTERN["human"]
    assert [(s.kind, s.x, s.y, s.race) for s in old.sites] == [(s.kind, s.x, s.y, s.race) for s in new.sites]
    assert [s.name for s in old.sites] != [s.name for s in new.sites]


def test_four_peoples_are_gone_from_new_worlds_but_not_from_old_ones():
    assert not RETIRED & set(rpg.PLAYABLE) and RETIRED <= set(rpg.PROFILE_BY_KEY)
    seen = set()
    for seed in range(6):
        w = generate_world(WorldConfig.preset("pocket", seed=seed, n_civilizations=12))
        seen |= {c.race for c in w.civilizations} | {s.race for s in w.sites} | {r for s in w.sites for r in s.residents}
    assert len(seen) > 8 and not RETIRED & seen
    old = config_of({"config": {"seed": 7}})
    assert old.retired_peoples and not old.eastern and not WorldConfig().retired_peoples


def test_realms_are_founded_by_old_peoples_and_courts_of_yao():
    seen = set()
    for seed in range(5):
        w = generate_world(WorldConfig.preset("pocket", seed=seed, n_civilizations=4))
        seen |= {c.race for c in w.civilizations}
    assert len(seen) > 6 and seen <= set(REALM_FOUNDERS)
    w = generate_world(WorldConfig.preset("smaller", seed=2, n_civilizations=14))
    races = [c.race for c in w.civilizations if c.founded <= 40]
    assert len(set(races)) < len(races) and len({c.name for c in w.civilizations}) == len(w.civilizations)      # several realms of a people
    old = config_of({"config": {"seed": 7}})
    assert not old.courts and WorldConfig().courts
    assert folk("rawulf") == "wolf yao" and OLDER_FOLK["rawulf"] == "okami"


# --------------------------------------------------------------- aspects ----
def test_a_pack_has_one_aspect_or_none():
    drawn = [aspect_of(7, f"pack{k}", "griffon", 12) for k in range(4000)]
    assert drawn == [aspect_of(7, f"pack{k}", "griffon", 12) for k in range(4000)]
    assert 0.30 < sum(map(bool, drawn)) / len(drawn) < 0.38 and set(drawn) == {""} | set(BY_ASPECT)
    assert not any(aspect_of(7, k, "orc", 2) or aspect_of(7, k, "wolf", 9) or aspect_of(7, k, "fire_dragon", 20) for k in range(300))
    assert "ancient" not in {aspect_of(7, k, "troll", 5) for k in range(2000)}
    assert len(STEEPED) > 60


def test_aspects_change_what_a_monster_can_do():
    plain = MonsterTemplate.from_creature(FAUNA_BY_KEY["griffon"])
    assert varied(plain, "") is plain
    flame, frost, iron, old = (varied(plain, a) for a in ("flame", "frost", "iron", "ancient"))
    assert flame.name == "Flame Qiongqi" and flame.resist["fire"] > plain.resist["fire"] and flame.resist["water"] < plain.resist["water"]
    assert frost.attacks[0].condition == "slowed" and iron.ac < plain.ac and old.hp.mean > plain.hp.mean and old.xp > plain.xp
    loner = varied(MonsterTemplate.from_creature(FAUNA_BY_KEY["cyclops"]), "frost")
    assert any(b.area and b.realm == "water" for b in loner.attacks) and not any(b.area for b in frost.attacks)      # packs do not breathe
    for key in STEEPED:
        for aspect in BY_ASPECT:
            assert varied(MonsterTemplate.from_creature(FAUNA_BY_KEY[key]), aspect).aspect == aspect


def test_packs_of_one_species_with_different_aspects_stand_apart():
    foes = [Creature("troll", "monster", 8, 5 + k, 5, 100, 0, f"p{k}", "", asp) for k, asp in enumerate(("", "flame", "flame", "yin"))]
    battle = Battle(rpg.create_party([("Vi", "dane", "samurai"), ("Bo", "dwarf", "fighter")], seed=3), foes)
    assert sorted(g.name for g in battle.groups) == ["1 Shanxiao", "1 Yin Shanxiao", "2 Flame Shanxiao"]
    assert all(battle.sources[m.uid].aspect == m.template.aspect for g in battle.groups for m in g.members)


def test_no_class_has_a_japanese_name():
    names = {c.key: c.name for c in rpg.CLASSES}
    assert names["samurai"] == "Sword Cultivator" and names["ninja"] == "Shadow Assassin" and len(set(names.values())) == len(names)
    texts = [*names.values(), *(i.name for i in rpg.ITEMS), *(f"{s.name} {s.description}" if hasattr(s, "description") else str(s) for s in rpg.SKILLS)]
    assert not [t for t in texts if re.search(r"samurai|\bninjas?\b", t, re.I)]


def test_no_weapon_or_skill_has_a_japanese_name():
    names = [i.name for i in rpg.ITEMS] + [s.name for s in rpg.SKILLS]
    assert not [n for n in names if re.search(r"katana|wakizashi|naginata|shuriken|muramasa|bushido|jutsu|ninja", n, re.I)]
    item = rpg.ITEM_BY_KEY
    assert item["katana"].name == "Miao Dao" and item["muramasa_blade"].name == "Blood-Drinking Dao"
    assert len({i.name for i in rpg.ITEMS}) == len({i.key for i in rpg.ITEMS})
