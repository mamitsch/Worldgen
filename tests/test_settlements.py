"""Settlements stage: living realms, their towns, villages, farms and mines, mixed towns and local layout.

Run with:  python -m pytest tests/test_settlements.py
"""
import os
import sys
from dataclasses import asdict

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from worldgen import WorldConfig, generate_world          # noqa: E402
from worldgen.data import materials as M                  # noqa: E402
from worldgen.data.races import RACES                     # noqa: E402
from worldgen.data.relations import (HALVES, MIXING, RELATIONS, HATED, compatibility, compatible, great, halves_of,   # noqa: E402
                                     quarter_name)
from worldgen.export import ascii_map                     # noqa: E402
from worldgen.history import legends                      # noqa: E402
from worldgen.stages.biomes import Biome, CATEGORY        # noqa: E402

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


def test_same_seed_same_settlements():
    a, b = world(5), generate_world(WorldConfig.preset(SIZE, seed=5))
    assert [asdict(s) for s in a.sites] == [asdict(s) for s in b.sites]
    assert np.array_equal(a.fields["territory"], b.fields["territory"])


def test_peoples_are_still_alive():
    for size in ("pocket", "smaller"):
        for seed in range(1, 9):
            w = generate_world(WorldConfig.preset(size, seed=seed))
            living = [c for c in w.civilizations if c.fallen is None]
            assert living, (size, seed)
            for c in living:
                assert c.population > 0 and w.sites[c.capital].ruined is None
    for w in worlds():
        assert sum(c.fallen is None for c in w.civilizations) >= 2


def test_every_realm_has_towns_villages_and_farms():
    kinds = set()
    for w in worlds():
        cfg = w.config
        for c in w.civilizations:
            if c.fallen is not None:
                continue
            sites = [w.sites[i] for i in c.sites]
            have = {s.kind for s in sites}
            kinds |= have
            assert "capital" in have and "farm" in have, (c.name, have)
            assert c.population == sum(s.population for s in sites)
        for s in _built(w):
            if s.ruined is not None or s.civ_id is None:
                assert not s.rank and not s.residents
                continue
            assert s.rank in ("city", "town", "village", "hamlet")
            if s.parent is None:
                want = ("city" if s.population >= cfg.city_population else
                        "town" if s.population >= cfg.town_population else "village")
                assert s.rank == want
                assert s.kind != "town" or s.rank == "town"
            else:
                p = w.sites[s.parent]
                assert s.kind in ("village", "farm", "mine") and s.subtype and s.resources
                assert p.civ_id == s.civ_id and p.parent is None and p.ruined is None
                assert s.founded >= p.founded or s.founded >= w.civilizations[s.civ_id].founded
                assert s.founded <= cfg.history_years
                dx = abs(s.x - p.x)
                assert min(dx, cfg.width - dx) <= 6 and abs(s.y - p.y) <= 6
    assert {"capital", "city", "town", "village", "farm", "mine"} <= kinds


def test_one_site_per_tile_on_land_of_its_realm():
    for w in worlds():
        seen = set()
        for s in _built(w):
            assert (s.x, s.y) not in seen
            seen.add((s.x, s.y))
            assert CATEGORY[Biome(int(w.fields["biome"][s.y, s.x]))] not in ("ocean", "lake", "glacier")
            if s.ruined is None and s.civ_id is not None:
                assert int(w.fields["territory"][s.y, s.x]) == s.civ_id
        t = w.fields["territory"]
        assert set(np.unique(t)) <= {-1} | {c.id for c in w.civilizations if c.fallen is None}
        assert not (t[w.fields["ocean"]] >= 0).any()


def test_farms_and_mines_suit_people_and_land():
    races = {r.key: r for r in RACES}
    subtypes = set()
    for w in worlds():
        for s in _built(w):
            if s.kind not in ("farm", "mine"):
                continue
            subtypes.add(s.subtype)
            cat = CATEGORY[Biome(int(w.fields["biome"][s.y, s.x]))]
            race = races[s.race]
            if s.subtype == "fungus caverns":
                assert race.underground
            if s.subtype == "forest garden":
                assert cat == "forest" and s.race in ("elf", "faerie", "trynnie")
            if s.subtype in ("grain farm", "cattle ranch", "horse pasture"):
                assert cat == "grassland"
            if s.kind == "mine":
                assert cat in ("mountain", "hills") or race.underground
                rocks = [M.BY_KEY[l.material] for l in w.column(s.x, s.y).layers]
                if s.subtype.endswith("quarry"):
                    assert rocks[0].key == s.resources[0]
                else:                                    # the rock of the tile can host what the mine digs
                    hosted = [m for m in M.DEPOSIT_MATERIALS
                              if any(o.form in M.UNDERGROUND_FORMS and M.host_matches(o.host, r)
                                     for o in m.occurrences for r in rocks)]
                    goods = {g for m in hosted for g in (m.key.replace("_", " "), *m.yields)} | {"coal"}
                    assert set(s.resources) <= goods, (s.subtype, s.resources)
    assert len(subtypes) >= 8


def test_compatibility_table():
    keys = [r.key for r in RACES if r.civilized]
    for a in keys:
        assert compatibility(a, a) == 1.0
        for b in keys:
            assert compatibility(a, b) == compatibility(b, a) and 0.0 <= compatibility(a, b) <= 1.0
    assert compatible("human", "dwarf") and compatible("elf", "faerie") and compatible("mook", "umpani")
    assert not compatible("umpani", "trang") and not compatible("rattkin", "trynnie")
    assert not any(compatible("rapax", b) for b in keys if b != "rapax")


def test_mixed_towns_only_among_compatible_peoples():
    mixed = 0
    for seed in range(1, 13):
        w = world(seed)
        for s in _built(w):
            if not s.residents:
                continue
            own = w.civilizations[s.civ_id].race
            assert sum(s.residents.values()) == s.population and next(iter(s.residents)) == own
            assert s.residents[own] >= s.population * 0.5
            assert s.mixed == (s.residents[own] <= s.population * 0.9)
            for race in s.residents:
                if race in HALVES:
                    continue                                              # see the tests of the quarters
                assert race == own or compatibility(own, race) > 0.0      # never sworn enemies
                if race != own and race != s.race:
                    others = [c for c in w.civilizations if c.race == race and c.fallen is None]
                    assert others                                         # the guests have a living realm to come from
                    assert max(compatibility(own, race) + min(0.3, w.civilizations[s.civ_id].relations.get(c.id, 0) / 400)
                               for c in others) >= MIXING
            if len(s.residents) > 1:
                assert s.rank in ("city", "town")
            mixed += s.mixed
    assert mixed >= 5


def test_half_peoples_live_in_quarters_of_their_own():
    seen, low = 0, 0
    for seed in (1, 2, 3, 4, 6):
        w = world(seed)
        for s in _built(w):
            halves, homes = halves_of(s), [st for st in w.structures(s.id) if st.quarter and st.kind == "building"]
            assert bool(halves) == bool(s.quarter) == bool(homes) == bool(quarter_name(s))
            if not halves:
                continue
            own = w.civilizations[s.civ_id].race
            assert s.rank in ("city", "town") and s.quarter in ("low", "fair")
            assert all(great(own) in ("human", HALVES[h]) for h in halves) and sum(halves.values()) < s.population / 4
            assert [st.role for st in homes if st.role] == ["shop_quarter"]
            assert len(homes) < len([st for st in w.structures(s.id) if st.kind == "building"]) / 2
            seen, low = seen + 1, low + (s.quarter == "low")
    assert seen > 20 and seen / 2 < low < seen


def test_dwarves_and_elves_hate_each_other_and_others_get_along():
    assert not compatible("dwarf", "elf") and compatible("dwarf", "elf") != compatibility("dwarf", "elf", halves=False)
    assert compatibility("elf", "dane") > compatibility("elf", "human") > compatibility("human", "dane") >= MIXING
    assert compatibility("human", "dwarf") > compatibility("dwarf", "dane") >= MIXING
    w = world(9)                                                          # with a realm of dwarves and one of elves
    a, b = (next(c for c in w.civilizations if c.race == r) for r in ("dwarf", "elf"))
    assert a.relations[b.id] < 0 and RELATIONS[HATED] < -15
    assert not any("elf" in s.residents and "dwarf" in s.residents for s in w.sites)


def test_worlds_from_before_have_no_quarters():
    w = generate_world(WorldConfig.preset("pocket", seed=2, halves=False))
    assert not any(s.quarter or halves_of(s) for s in w.sites)


def test_ground_and_structures():
    for w in worlds():
        cfg = w.config
        n, S = cfg.region_tiles_per_world_tile, cfg.region_tile_voxels
        for s in _built(w):
            assert s.x * n <= s.rx and s.rx + s.extent <= (s.x + 1) * n
            assert s.y * n <= s.ry and s.ry + s.extent <= (s.y + 1) * n
        for s in [t for t in _built(w) if t.id % 7 == 0]:
            sts = w.structures(s.id)
            assert sts == w.structures(s.id) and any(st.kind == "building" for st in sts)
            for st in sts:
                assert s.rx * S <= st.x and st.x + st.w <= (s.rx + s.extent) * S
                assert s.ry * S <= st.y and st.y + st.h <= (s.ry + s.extent) * S
            if s.kind == "farm" and s.extent == 3:
                fields = [st for st in sts if st.kind in ("field", "pond")]
                assert len(fields) == 16
                assert all(st.level == (-1 if s.subtype == "fungus caverns" else 0) for st in fields)


def test_places_for_inn_and_shops():
    from worldgen.layout import ROLES, service_buildings
    for w in worlds():
        for s in _built(w):
            if s.ruined is not None or s.civ_id is None or s.id % 3:
                assert s.ruined is None or not service_buildings(w, s.id)
                continue
            have = service_buildings(w, s.id)
            if s.rank == "hamlet":
                assert not have
            else:
                assert "inn" in have and "shop_general" in have, (s.kind, s.rank, s.style)
                assert set(have) == set(ROLES[s.rank]) | ({"shop_quarter"} if s.quarter else set()), (s.kind, s.rank, s.style, sorted(have))
                assert len({st.room for st in have.values()}) == len(have)


def test_settlement_stands_on_dry_ground():
    w = world(7)
    S = w.config.chunk_size
    for s in [t for t in _built(w) if t.ruined is None][::9]:
        k = s.extent
        c = w.chunk(s.rx + k // 2, s.ry + k // 2)
        lx = 0 if k % 2 == 0 else S // 2
        z = int(c.surface[lx, lx])
        assert int(c.materials[lx, lx, z + 1]) not in (M.mid("water"), M.mid("ice")), (s.kind, s.subtype)


def test_areas_share_a_settlement_across_their_border():
    w = world(7)
    S = w.config.chunk_size
    farm = next(s for s in w.sites if s.kind == "farm" and s.extent == 3 and s.subtype != "fungus caverns"
                and s.style != "grove")
    west = w.area(farm.rx - 1, farm.ry, 2, 3)            # the border runs through the farm's western fields
    east = w.area(farm.rx + 1, farm.ry, 2, 3)
    assert farm.id in west.sites and farm.id in east.sites
    mine = lambda a: {st for st in a.structures if st.site_id == farm.id}
    assert mine(west) and mine(east) and mine(west) | mine(east) == set(w.structures(farm.id))
    whole = w.area(farm.rx - 1, farm.ry, 4, 3)           # computed last, yet it matches both halves
    assert set(whole.structures) == set(west.structures) | set(east.structures)
    key = lambda p: (p.x, p.y, p.z, p.species)
    assert sorted(map(key, whole.plants)) == sorted(map(key, west.plants + east.plants))
    assert np.array_equal(whole.materials[:2 * S], west.materials)
    # nothing wild grows or roams on the fields and between the houses
    ground = [st for st in whole.structures if st.level == 0]
    assert ground
    for p in whole.plants:
        assert p.layer != 0 or not any(st.covers(p.x, p.y) for st in ground)
    for c in whole.creatures:
        assert c.layer != 0 or not any(st.covers(c.x, c.y) for st in ground)
    info = whole.settlements(w)
    assert info[0]["name"] == farm.name and info[0]["structures_here"] == info[0]["structures"]


def test_reports_show_settlements():
    w = world(7)
    text = legends.settlements(w)
    village = next(s for s in w.sites if s.kind == "village" and s.parent is not None)
    assert village.name in text and village.subtype in text
    rows = ascii_map(w).splitlines()
    farm = next(s for s in w.sites if s.kind == "farm")
    assert rows[farm.y][farm.x] == "f"
    live = w.summary()["living_sites"]
    assert live["farm"] == sum(s.kind == "farm" for s in w.sites) and live["village"] > 0


def test_walls_have_a_gate_on_each_side():
    checked = 0
    for w in worlds():
        for s in _built(w):
            sts = w.structures(s.id)
            wall, gates = [st for st in sts if st.kind == "wall"], [st for st in sts if st.kind == "gate"]
            assert len(gates) == (4 if wall else 0)
            if not wall:
                continue
            checked += 1
            n, (x0, y0) = w.site_plan(s.id).size, (min(st.x for st in wall), min(st.y for st in wall))
            for i in range(n):
                for x, y in ((i, 0), (i, n - 1), (0, i), (n - 1, i)):      # the ring is closed except for the gates
                    here = {st.kind for st in wall + gates if st.covers(x0 + x, y0 + y)}
                    assert here == ({"gate"} if i in (n // 2, n // 2 + 1) else {"wall"}), (s.id, x, y)
            houses = [st for st in sts if st.kind == "building" and st.level == 0]
            assert not any(h.covers(q.x + i, q.y + j) for q in wall + gates for h in houses for i in range(q.w) for j in range(q.h))
    assert checked


def test_towns_below_the_ground_have_stairs_from_the_surface():
    from worldgen.layout import service_buildings
    checked = 0
    for w in worlds():
        for s in _built(w):
            sts = w.structures(s.id)
            stairs = [st for st in sts if st.kind == "entrance"]
            assert s.ruined is None or not stairs
            solid = [st for st in sts if st.level == 0 and st.kind in ("building", "wall", "entrance")]
            for st in stairs:
                room = w.site_plan(s.id).rooms[st.room]
                assert st.level == 0 and room.level < 0
                assert room.x <= st.x - w.site_plan(s.id).region_tile[0] * w.config.region_tile_voxels <= room.x + room.w - st.w
                assert not any(o is not st and o.x < st.x + st.w and st.x < o.x + o.w and o.y < st.y + st.h and st.y < o.y + o.h for o in solid)
            if s.ruined is None and s.civ_id is not None:      # each service can be reached from the open
                for role, house in service_buildings(w, s.id).items():
                    assert house.kind == "building"
                    if house.level < 0:
                        checked += 1
                        assert any(st.role == role for st in stairs), (s.id, role)
    assert checked


def test_no_pack_lives_between_the_houses_of_a_town():
    """Also in towns without a paved yard, where the houses stand among trees."""
    from worldgen.sim import LifeSim
    w = generate_world(WorldConfig.preset("smaller", seed=7, courts=False))      # the world where these two towns stand
    v = w.config.voxels_per_tile
    for name in ("Kedodo", "Miha"):
        s = next(s for s in w.sites if s.name == name)
        sim = LifeSim(w)
        sim.activate((s.x * v + v // 2) // w.config.chunk_size - 6, (s.y * v + v // 2) // w.config.chunk_size - 6, 12, 12)
        sts = [st for st in w.structures(s.id) if st.kind in ("building", "wall", "gate") and st.level == 0]
        x0, y0, x1, y1 = min(st.x for st in sts), min(st.y for st in sts), max(st.x + st.w for st in sts), max(st.y + st.h for st in sts)
        assert sts and not [c for c in sim.creatures(layer=0) if x0 <= c.x < x1 and y0 <= c.y < y1]
