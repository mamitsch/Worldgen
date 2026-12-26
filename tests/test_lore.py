"""The names of the eastern world: complete, unambiguous, and without effect on worlds and games made before them."""
import re

from worldgen import WorldConfig, generate_world, rpg
from worldgen.data.fauna import FAUNA
from worldgen.data.lore import CREATURES, PEOPLES, about, called, folk
from worldgen.data.races import RACES
from worldgen.language import EASTERN, PHONOLOGIES, Language
from worldgen.words import a, plural

OLD = re.compile(r"T'Rang|Umpani|Rattkin|\bMunk|\bGorn\b|\bDane\b|Helazoid|Trynnie|Rapax|Felpurr|Rawulf|\bMook|Dracon\b|Faerie|Hobbit|Gnome|"
                 r"Savant|Rynjin|Bleeb|Crocosaur|Hogar|\bFlack|Murphy|Creeping Coin|Mana\b", re.I)


def test_every_name_belongs_to_a_creature_and_only_one():
    keys = {c.key for c in FAUNA}
    assert set(CREATURES) <= keys
    names = [called(k) for k in keys]
    assert len(set(names)) == len(names)
    assert set(PEOPLES) == {r.key for r in RACES if not r.key.startswith("ancient")} & set(PEOPLES)
    assert {r.key for r in rpg.races.PLAYABLE} <= set(PEOPLES) if hasattr(rpg.races.PLAYABLE[0], "key") else set(rpg.races.PLAYABLE) <= set(PEOPLES)


def test_nothing_from_wizardry_is_left_to_read():
    texts = [called(c.key) for c in FAUNA] + [about(c.key) for c in FAUNA] + [f"{n} {t}" for n, t in PEOPLES.values()]
    texts += [r.name for r in RACES] + [f"{i.name} {i.description}" for i in rpg.ITEMS] + [s.name for s in rpg.SPELLS]
    found = [t for t in texts if OLD.search(t)]
    assert not found


def test_names_read_well_in_a_sentence():
    assert called("orc") == "lesser oni" and called("wolf") == "wolf" and called("giant_rat") == "giant rat"
    assert plural("lesser oni") == "lesser oni" and plural("jiangshi") == "jiangshi" and plural("wolf") == "wolves"
    assert folk("trang") == "tsuchigumo" and a(called("orc")) == "a lesser oni"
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
