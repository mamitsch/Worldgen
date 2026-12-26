"""History stage: figures, dynasties, faiths, trade, wars, works, languages and ruin plans.

Run with:  python -m pytest tests/test_history.py
"""
import json
import os
import sys
from dataclasses import asdict

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from worldgen import WorldConfig, generate_world          # noqa: E402
from worldgen.data.cultures import CULTURE_BY_RACE, HEREDITARY   # noqa: E402
from worldgen.data.races import RACES                     # noqa: E402
from worldgen.export import world_to_dict                 # noqa: E402
from worldgen.history import legends                      # noqa: E402
from worldgen.language import Language                    # noqa: E402

SIZE = 65
SEEDS = (3, 5, 7, 11)
_cache = {}


def _built(w):
    """The sites somebody built; the lairs of the danger zones are only holes in the ground,
    and the strongholds beside them follow rules of their own, see test_strongholds.py."""
    return [s for s in w.sites if s.kind not in ("lair", "stronghold")]


def world(seed=3):
    if seed not in _cache:
        _cache[seed] = generate_world(WorldConfig.preset(SIZE, seed=seed))
    return _cache[seed]


def worlds():
    return [world(s) for s in SEEDS]


def _history(w):
    return json.dumps([[asdict(o) for o in part] for part in (
        w.events, w.sites, w.civilizations, w.figures, w.dynasties, w.deities, w.religions, w.artifacts, w.books,
        w.trade_routes, w.wars)], sort_keys=True)


def test_same_seed_same_history():
    again = generate_world(WorldConfig.preset(SIZE, seed=3))
    assert _history(world(3)) == _history(again)
    assert _history(world(3)) != _history(world(5))


def test_every_culture_is_defined():
    for race in RACES:
        if race.civilized:
            assert race.key in CULTURE_BY_RACE, race.key
    assert "ancient" in CULTURE_BY_RACE


def test_events_are_chronological_and_linked():
    for w in worlds():
        assert [e.id for e in w.events] == list(range(len(w.events)))
        years = [e.year for e in w.events]
        assert years == sorted(years)
        for e in w.events:
            assert e.civ_id is None or 0 <= e.civ_id < len(w.civilizations)
            assert e.site_id is None or 0 <= e.site_id < len(w.sites)
            for fid in e.figures:
                assert e.id in w.figures[fid].events
            assert e.artifact_id is None or 0 <= e.artifact_id < len(w.artifacts)
            assert e.war_id is None or 0 <= e.war_id < len(w.wars)
        assert len({e.kind for e in w.events}) >= 15          # a history, not three event types


def test_young_realms_do_not_die_of_arcane_accidents():
    """The weakness of the placeholder: peoples wiped out by wild magic in their first years."""
    for seed in range(1, 9):
        w = world(seed)
        learned = {(e.civ_id, e.cause): e.year for e in w.events if e.kind == "discovery"}
        for e in w.events:
            if e.kind in ("calamity", "surge"):
                civ = w.civilizations[e.civ_id]
                assert e.year - civ.founded > 25, e.text
                assert "ley_tapping" in civ.techs, e.text        # impossible before the ley lines are tapped
                assert learned.get((civ.id, "ley_tapping"), e.year) <= e.year, e.text
        for c in w.civilizations:
            if c.fallen is not None:
                assert c.fallen - c.founded > 20, (c.name, c.founded, c.fallen, c.fall_cause)
                assert c.fall_cause


def test_fallen_and_living_realms_are_consistent():
    for w in worlds():
        for c in w.civilizations:
            assert (c.fallen is not None) == (len(c.sites) == 0)
            if c.fallen is None:
                ruler = w.figures[c.ruler]
                assert ruler.died is None and ruler.role == "ruler" and ruler.civ_id == c.id
                assert w.sites[c.capital].kind == "capital" and c.capital in c.sites
                assert c.population == sum(w.sites[s].population for s in c.sites)
            assert c.rulers and len(set(c.rulers)) == len(c.rulers)
            assert c.language and c.meaning and c.domains
            for s in c.sites:
                assert w.sites[s].civ_id == c.id and w.sites[s].ruined is None
        for s in _built(w):
            assert s.meaning and s.style and s.race
            if s.ruined is not None:
                assert s.ruin_cause and s.notes and s.population == 0
                assert s.kind in ("ruin", "precursor_vault")
    assert any(c.fallen is not None for w in map(world, range(1, 9)) for c in w.civilizations)


def test_figures_and_dynasties():
    for w in worlds():
        for f in w.figures:
            assert f.name and f.meaning and len(f.traits) == 2
            assert f.died is None or f.died >= f.born
            for p in f.parents:
                assert f.id in w.figures[p].children and w.figures[p].born < f.born
            if f.died is not None:
                assert f.death_cause and f.buried_at is not None
        for d in w.dynasties:
            civ = w.civilizations[d.civ_id]
            assert CULTURE_BY_RACE[civ.race].government in HEREDITARY
            assert d.rulers[0] == d.founder and set(d.rulers) <= set(civ.rulers)
            assert d.ended is None or d.ended >= d.founded
        for c in w.civilizations:
            hereditary = CULTURE_BY_RACE[c.race].government in HEREDITARY
            assert (c.dynasty is not None) == (hereditary and c.fallen is None) or c.fallen is not None
    assert any(len(d.rulers) >= 3 for w in worlds() for d in w.dynasties)       # lines that last


def test_languages_give_each_people_its_own_names():
    a, b = Language(1, "dwarf"), Language(1, "elf")
    assert a.root("iron") == Language(1, "dwarf").root("iron")
    assert a.root("iron") != Language(2, "dwarf").root("iron") or a.root("hold") != Language(2, "dwarf").root("hold")
    assert a.compound("iron", "hold")[1] == "Ironhold" == b.compound("iron", "hold")[1]
    assert a.compound("iron", "hold")[0] != b.compound("iron", "hold")[0]
    assert a.compound("iron", "hold")[0].lower().startswith(a.root("iron"))
    assert len({a.root(c) for c in ("iron", "hold", "stone", "star", "river", "oath", "wolf", "deep")}) == 8
    w = world()
    assert {c.race for c in w.civilizations} <= set(w.languages)
    assert len({lang.name for lang in w.languages.values()}) == len(w.languages)


def test_faiths():
    for w in worlds():
        for r in w.religions:
            assert r.deities and all(0 <= d < len(w.deities) for d in r.deities)
            assert r.parent is None or (r.parent < r.id and r.founder is not None and r.tenets)
            assert r.sites == sum(1 for s in w.sites if s.ruined is None and s.religion == r.id)
        for d in w.deities:
            assert d.name and d.epithet.startswith("the ") and d.spheres
    assert any(r.parent is not None for w in worlds() for r in w.religions)      # schisms happen


def test_trade_routes_follow_the_land():
    for w in worlds():
        W = w.config.width
        assert w.trade_routes
        for r in w.trade_routes:
            a, b = w.sites[r.a], w.sites[r.b]
            assert r.path[0] == (a.x, a.y) and r.path[-1] == (b.x, b.y)
            for (x0, y0), (x1, y1) in zip(r.path, r.path[1:]):
                assert min(abs(x0 - x1), W - abs(x0 - x1)) <= 1 and abs(y0 - y1) <= 1
            assert r.goods_ab and r.goods_ba and not set(r.goods_ab) & set(b.resources)
            if r.closed is None:
                assert a.ruined is None and b.ruined is None
            else:
                assert r.closed >= r.opened and r.close_cause
            if r.mode == "land":
                wet = sum(w.tile(x, y).water in ("ocean", "lake") for x, y in r.path)
                assert wet * 2 <= len(r.path)


def test_wars_have_causes_and_ends():
    for w in worlds():
        for war in w.wars:
            assert war.cause and war.name and war.attacker != war.defender
            assert all(w.events[e].war_id == war.id for e in war.battles)
            if war.end is not None:
                assert war.outcome and war.end >= war.start
            else:
                assert w.civilizations[war.attacker].fallen is None and w.civilizations[war.defender].fallen is None
    assert sum(len(w.wars) for w in worlds()) >= 4


def test_artifacts_can_always_be_found():
    for w in worlds():
        assert w.artifacts
        for a in w.artifacts:
            assert a.name and a.meaning and a.material and a.history
            assert (a.holder is None) != (a.site_id is None), a      # carried or lying somewhere, never both
            if a.holder is not None:
                assert w.figures[a.holder].died is None and not a.lost, a
            if a.maker is not None:
                assert w.figures[a.maker].born < a.made
            assert a.depicts is None or w.events[a.depicts].year <= a.made
        assert sum(a.civ_id is None for a in w.artifacts) == sum(s.kind == "precursor_vault" for s in w.sites)


def test_books_are_about_things_that_happened():
    for w in worlds():
        assert w.books
        for b in w.books:
            author = w.figures[b.author]
            assert author.born < b.year and b.title and b.native_title
            assert b.lost == (not any(w.sites[c].ruined is None for c in b.copies))
            assert b.destroyed == (not b.copies)
            assert len(set(b.copies)) == len(b.copies)
            store = {"figure": w.figures, "war": w.wars, "deity": w.deities, "route": w.trade_routes,
                     "dynasty": w.dynasties, "site": w.sites}.get(b.subject_kind)
            if store is not None:
                assert 0 <= b.subject_id < len(store)
            if b.form == "biography":
                assert w.figures[b.subject_id].died <= b.year
            if b.subject_kind == "war":
                assert w.wars[b.subject_id].end <= b.year


def _overlap(a, b):
    return a.level == b.level and a.x < b.x + b.w and b.x < a.x + a.w and a.y < b.y + b.h and b.y < a.y + a.h


def test_site_plans_are_sound():
    for w in worlds():
        for s in _built(w):
            p = w.site_plan(s.id)
            assert p.to_dict() == w.site_plan(s.id).to_dict()
            assert p.style == s.style and len(p.rooms) >= 6
            for r in p.rooms:
                assert 0 <= r.x and r.x + r.w <= p.size and 0 <= r.y and r.y + r.h <= p.size, (s.style, r)
            assert not any(_overlap(a, b) for a in p.rooms for b in p.rooms if a.id < b.id), s.style
            seen, todo = {0}, [0]                     # every room can be reached
            while todo:
                for n in p.rooms[todo.pop()].links:
                    if n not in seen:
                        seen.add(n)
                        todo.append(n)
            assert len(seen) == len(p.rooms), s.style
            rx, ry = p.region_tile
            n = w.config.region_tiles_per_world_tile
            assert s.x * n <= rx < (s.x + 1) * n and s.y * n <= ry < (s.y + 1) * n
            assert len(p.grid(0)) == p.size


def test_ruins_hold_what_the_chronicle_lost_there():
    for w in worlds():
        for s in _built(w):
            p = w.site_plan(s.id)
            lying = sorted(a.id for a in w.artifacts if a.site_id == s.id)
            assert sorted(i for r in p.rooms for i in r.artifacts) == lying
            assert sorted(i for r in p.rooms for i in r.books) == sorted(b.id for b in w.books if s.id in b.copies)
            assert sorted(i for r in p.rooms for i in r.tombs) == sorted(f.id for f in w.figures if f.buried_at == s.id)


def test_plan_follows_culture_and_cause():
    styles, causes = {}, {}
    for seed in range(1, 9):
        w = world(seed)
        for s in _built(w):
            assert s.style == CULTURE_BY_RACE[s.race].architecture
            p = w.site_plan(s.id)
            styles.setdefault(s.style, p)
            if s.ruined is not None:
                causes.setdefault(s.ruin_cause, []).append(p)
            else:
                assert all(r.condition == "intact" for r in p.rooms) and not p.cause
    assert min(r.level for r in styles["hall"].rooms) <= -2          # dwarves and gnomes dig
    assert max(r.level for r in styles["tower"].rooms) >= 2
    assert all(r.level < 0 for r in styles["vault"].rooms[1:])
    assert {"cataclysm", "razed", "arcane_surge"} <= set(causes)
    for p in causes["razed"]:
        assert any(r.condition in ("burned", "collapsed", "looted") for r in p.rooms)
    for p in causes["arcane_surge"]:
        assert any(r.condition == "fused" for r in p.rooms) and "crater of fused glass" in p.features
    for p in causes["cataclysm"]:
        assert p.rooms_of("ley core")[0].condition == "dormant"
    for p in causes.get("plague", []) + causes.get("abandoned", []) + causes.get("famine", []):
        assert not any(r.condition == "burned" for r in p.rooms)


def test_export_and_legends():
    w = world()
    d = world_to_dict(w)
    text = json.dumps(d)
    assert len(d["ruin_plans"]) == sum(s.ruined is not None for s in w.sites)
    for key in ("figures", "dynasties", "religions", "artifacts", "books", "trade_routes", "wars", "languages"):
        assert d[key], key
    assert w.sites[0].name in text
    out = legends.overview(w)
    assert all(c.name in out for c in w.civilizations)
    assert legends.describe_site(w, 0) and legends.biography(w, 0) and legends.chronicle(w, 0)


if __name__ == "__main__":
    pytest.main([__file__, "-q"])


def test_peoples_of_a_large_world_meet():
    w = generate_world(WorldConfig.preset("large", seed=4))
    owner = {s.id: s.civ_id for s in w.sites}
    assert sum(owner[r.a] != owner[r.b] for r in w.trade_routes) > 40 and len(w.wars) > 4
    assert sum(s.mixed for s in w.sites) > 10
