"""Dungeons: the rules of depth, the floors, and what a party can do in them (worldgen.dungeon)."""
import json
import random
from collections import deque

import pytest

from worldgen import WorldConfig, generate_world
from worldgen.core import py_rng
from worldgen.data import fauna
from worldgen.dungeon.gen import Pack
from worldgen.dungeon import (BOSS, HORDE, LOCKED, QUEEN, SECRET, STANDARD, THEMES, TITAN, UNIQUE, WALL, WARLORD, Chest,
                              Delve, DungeonBook, Fountain, Trap, autoplay, dungeon_sites, generate_dungeon, make_boss,
                              make_pack, monster_template, spawn_pack, theme_of)
from worldgen.play import Frontier, GameClock
from worldgen.play.gather import nodes
from worldgen.dungeon.delve import DIRECTIONS
from worldgen.rpg import Encounter, Flee, Party, Rally, create_character, create_party
from worldgen.rpg import rules as R
from worldgen.rpg.actor import Condition

SPECS = [("Brenna", "dwarf", "fighter"), ("Kell", "human", "samurai"), ("Pip", "hobbit", "thief"),
         ("Ysa", "elf", "ranger"), ("Ol", "human", "priest"), ("Sil", "elf", "mage")]


def party_at(level, seed=1):
    party = create_party(SPECS, seed=seed)
    rng = random.Random(seed)
    for m in party.members:
        m.rise_to(level, rng)
    return party


@pytest.fixture(scope="module")
def world():
    return generate_world(WorldConfig.preset("pocket", seed=7))


@pytest.fixture(scope="module")
def many():
    return [generate_dungeon(seed, 1 + seed % 6, 3 * (1 + seed % 3)) for seed in range(40)]


def reach(floor, through):
    seen, q = {floor.up}, deque([floor.up])
    while q:
        x, y = q.popleft()
        for n in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if n not in seen and floor.tile(*n) in through:
                seen.add(n)
                q.append(n)
    return seen


# ------------------------------------------------------------- the rules of depth
def test_number_of_floors_is_a_multiple_of_three(world):
    for wanted, got in ((1, 3), (3, 3), (4, 6), (6, 6), (7, 9)):
        assert generate_dungeon(1, 1, wanted).depth == got
    for s in dungeon_sites(world):
        d = world.dungeon(s.id)
        assert d.depth >= 3 and d.depth % 3 == 0


def test_each_floor_is_one_level_above_the_last(many):
    for d in many:
        assert [f.tier for f in d.floors] == [d.surface_level + i for i in range(1, d.depth + 1)]


def test_encounters_are_one_of_the_three_kinds(many):
    seen = set()
    for d in many:
        for f in d.floors:
            for p in list(f.packs.values()) + f.wandering:
                seen.add(p.kind)
                if p.kind == STANDARD:
                    assert all(level == f.tier for _, level, _ in p.groups)
                elif p.kind == HORDE:
                    assert all(level < f.tier for _, level, _ in p.groups)
                    assert sum(n for *_, n in p.groups) >= 3
                elif p.kind == UNIQUE:
                    assert [(level, n) for _, level, n in p.groups] == [(f.tier + 1, 1)] and p.name
    assert seen == {STANDARD, HORDE, UNIQUE, BOSS}


def test_a_boss_on_every_third_floor_and_nowhere_else(many):
    for d in many:
        assert [f.depth for f in d.floors if f.boss is not None] == list(range(3, d.depth + 1, 3))
        for f in d.floors:
            assert sum(p.kind == BOSS for p in f.packs.values()) == (f.depth % 3 == 0)


def test_a_horde_is_larger_than_the_same_pack_would_be():
    for t in range(60):
        p = make_pack(py_rng("h", t), 0, 0, HORDE, 6, "lair")
        assert p.groups[0][2] >= 3 and p.level < 6


# --------------------------------------------------------------------- floors
def test_same_seed_same_dungeon():
    a, b = generate_dungeon(5, 2, 6), generate_dungeon(5, 2, 6)
    assert a == b and a != generate_dungeon(6, 2, 6)


def test_everything_important_is_reachable(many):
    for d in many:
        for f in d.floors:
            open_ways = reach(f, (".", "+"))
            assert f.down is None or f.down in open_ways              # never only behind a lock or a secret door
            assert (f.down is None) == (f.depth == d.depth)
            if f.boss is not None:
                assert f.rooms[f.boss].center in open_ways
            everything = reach(f, (".", "+", LOCKED, SECRET))
            for at in list(f.chests) + list(f.fountains) + list(f.traps):
                assert at in everything
            for r in f.rooms:
                if r.kind == "secret":
                    assert r.center not in reach(f, (".", "+", LOCKED))
                    assert r.center in everything


def test_things_do_not_share_a_tile(many):
    for d in many:
        for f in d.floors:
            spots = list(f.chests) + list(f.fountains) + list(f.traps) + [f.up] + ([f.down] if f.down else [])
            assert len(spots) == len(set(spots))


def test_nothing_stands_in_the_way():
    """Over many floors: doors, passages and stairs stay clear, one can walk around everything, stairs lie in niches."""
    sides = ((0, -1), (1, 0), (0, 1), (-1, 0))
    around = lambda t: [(t[0] + dx, t[1] + dy) for dx, dy in sides]
    stairs = loose = things = 0
    for seed in range(60):
        d = generate_dungeon(seed, 1 + seed % 6, 9, sorted(THEMES)[seed % len(THEMES)])
        for f in d.floors:
            where = (seed, f.depth)
            doors = {(x, y) for y in range(f.size) for x in range(f.size) if f.tile(x, y) in ("+", LOCKED, SECRET)}
            assert not any(n in doors for t in doors if f.tile(*t) == "+" for n in around(t)), where
            ores = nodes(d.seed, f.depth, f)
            solid = [*f.chests, *f.fountains, *ores, *([f.gate] if f.gate else [])]
            things += len(solid)
            ends = [f.up] + ([f.down] if f.down else [])
            everything = [*solid, *ends, *f.traps]
            assert len(everything) == len(set(everything)), where
            for at in ends:
                stairs += 1
                open_sides = [n for n in around(at) if f.tile(*n) != WALL]
                loose += len(open_sides) > 1
                assert any(f.tile(*n) == WALL for n in around(at)) and not set(open_sides) & {*solid, *f.traps}, where
            for r in f.rooms:
                ahead = {n for t in {n for t in r.tiles() for n in around(t)} if not r.inside(*t) and f.tile(*t) != WALL for n in around(t)}
                mine = [t for t in solid if r.inside(*t)]
                assert not ahead & {*mine}, where
                assert all(any(f.tile(*n) == WALL for n in around(t)) for t in mine), where
                free = set(r.tiles()) - {*mine}
                seen, todo = set(), [min(free)]
                while todo:
                    t = todo.pop()
                    if t in free and t not in seen:
                        seen.add(t)
                        todo += around(t)
                assert seen == free and all(any(n in free for n in around(t)) for t in mine), where
            assert not any(n in doors for t in f.traps for n in (t, *around(t)) if not f.room_at(*t)), where
    assert things > 2000 and loose < stairs / 50


def test_a_save_from_before_the_places_finds_everything_again():
    d = generate_dungeon(5, 1, 6)
    old = Delve(d, party_at(6), clock=GameClock(), seed=1)
    for depth, f in enumerate(d.floors, 1):
        st, before = old.state[depth], {new: at for at, new in f.moved.items()}
        st.seen |= {before.get(t, t) for r in f.rooms for t in r.tiles()} | set(before.values())
        st.known_traps |= {before.get(t, t) for t in f.traps}
        st.spent_traps |= {before.get(t, t) for t in list(f.traps)[:2]}
        st.opened |= {0}
        st.cleared |= set(f.packs) - {f.boss}
    old.pos = old.prev = d.floor(1).rooms[0].center                 # where the stair was
    data = json.loads(json.dumps({**old.to_dict(), "contents": 2}))
    new = Delve(d, old.party, clock=old.clock).load(data)
    assert new.pos == d.floor(1).up and "ascend" in new.actions()
    for depth, f in enumerate(d.floors, 1):
        new.depth, st = depth, new.state[depth]
        assert st.known_traps == set(f.traps) and st.spent_traps == set(list(f.traps)[:2])
        assert st.opened == {0} and st.cleared == set(f.packs) - {f.boss}
        kinds = [x["kind"] for x in new.view()["features"]]
        assert kinds.count("chest") == len(f.chests) and kinds.count("fountain") == len(f.fountains) and "stair_up" in kinds


def test_dungeons_have_all_the_furniture(many):
    floors = [f for d in many for f in d.floors]
    assert sum(len(f.secret_doors()) for f in floors) / len(floors) > 0.8
    assert sum(len(f.fountains) for f in floors) / len(floors) >= 1
    assert sum(len(f.chests) for f in floors) / len(floors) >= 2
    assert all(f.traps for f in floors)


# ------------------------------------------------------------------ the world
def test_ruins_and_towns_have_dungeons_on_dry_land(world):
    sites = dungeon_sites(world)
    assert any(s.ruined is not None for s in sites) and any(s.ruined is None for s in sites)
    book = DungeonBook(world)
    for s in sites:
        d = world.dungeon(s.id)
        assert book.at(*d.entrance) is not None
        assert book.nearest(*d.entrance)[1] <= 2


def test_level_of_the_cell_sets_the_first_floor(world):
    town = next(s for s in dungeon_sites(world) if s.ruined is None and s.kind == "capital")
    frontier = Frontier(world, None, GameClock())
    book = DungeonBook(world, frontier, frontier.clock)
    frontier.start(*book.entrance(town))
    assert book.surface_level(town) == round(world.config.start_level)
    delve, notes = book.enter(town, party_at(1))
    assert delve.floor.tier == round(world.config.start_level) + 1 and notes[0].kind == "enter"
    ruin = next(s for s in dungeon_sites(world) if s.ruined is not None)
    before = len(frontier.records)
    assert book.surface_level(ruin) >= 1 and len(frontier.records) == before


# ------------------------------------------------------------------ the delve
@pytest.fixture
def quiet():
    """A delve without monsters or traps, for looking at one thing at a time."""
    d = generate_dungeon(11, 1, 3)
    for f in d.floors:
        f.packs = {k: p for k, p in f.packs.items() if p.kind == BOSS}
        f.traps, f.wandering = {}, []
    delve = Delve(d, party_at(3), clock=GameClock())
    delve.pos = delve.prev = d.floor(1).rooms[0].center         # off the stair, with room on all sides
    return delve


def walk(delve, target):
    for step in delve.path_to(target, through_unknown=True):
        delve.move(*step)


def test_walls_hold_and_the_map_grows(quiet):
    seen = len(quiet.here.seen)
    walk(quiet, quiet.floor.down)
    assert quiet.pos == quiet.floor.down and len(quiet.here.seen) > seen
    x, y = next((x, y) for y in range(1, 27) for x in range(1, 27)
                if quiet.floor.tile(x, y) == "." and quiet.floor.tile(x + 1, y) == WALL)
    quiet.pos = (x, y)
    assert quiet.move(1, 0)[0].kind == "wall" and quiet.pos == (x, y)


def test_secret_doors_look_like_wall_until_found():
    d = next(d for d in (generate_dungeon(s, 1, 3) for s in range(50)) if d.floor(1).secret_doors())
    delve = Delve(d, party_at(3), clock=GameClock())
    f = delve.floor
    f.traps, f.packs, f.wandering = {}, {}, []
    sx, sy = f.secret_doors()[0]
    delve.pos = next((sx + dx, sy + dy) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)) if f.tile(sx + dx, sy + dy) == ".")
    delve._look()
    assert delve.tile_shown(sx, sy) == WALL and not delve.passable(sx, sy)
    for _ in range(60):
        if any(n.kind == "secret_found" for n in delve.search()):
            break
    assert delve.passable(sx, sy) and delve.tile_shown(sx, sy) == SECRET


def test_a_boss_guards_the_stair(quiet):
    d = generate_dungeon(12, 1, 6)
    d.floor(3).traps, d.floor(3).wandering = {}, []
    delve = Delve(d, party_at(12), clock=GameClock())
    delve.depth = 3
    f = delve.floor
    f.packs = {f.boss: f.packs[f.boss]}
    delve.pos = f.down
    assert delve.descend()[0].kind == "guarded"
    delve.pos = delve.prev = f.up
    walk(delve, f.down)
    assert delve.fight is not None and delve.fight_pack.kind == BOSS
    assert delve.move(1, 0)[0].kind == "fight"
    delve.fight.run()
    kinds = [n.kind for n in delve.after_fight()]
    assert delve.over is None and "boss_slain" in kinds
    delve.pos = f.down
    assert delve.descend()[0].kind == "descend" and delve.depth == 4


def test_floor_traps_are_found_or_spring_once(quiet):
    f = quiet.floor
    x, y = quiet.pos
    at = (x + 1, y)
    f.traps = {at: Trap("gas", *at, 1000)}
    hp = sum(m.hp for m in quiet.members)
    kinds = [n.kind for n in quiet.move(1, 0)]
    while "trap" not in kinds:                       # noticed with the two percent that always remain
        kinds = [n.kind for n in quiet.move(1, 0)]
    assert at in quiet.here.spent_traps and (sum(m.hp for m in quiet.members) < hp
                                             or any(m.has("poisoned") for m in quiet.members))
    quiet.move(-1, 0)
    assert "trap" not in [n.kind for n in quiet.move(1, 0)]


def test_a_trap_can_be_noticed_and_disarmed(quiet):
    x, y = quiet.pos
    at = (x + 1, y)
    quiet.floor.traps = {at: Trap("blade", *at, -200)}
    assert quiet.move(1, 0)[0].kind == "trap_found" and quiet.pos == (x, y)
    assert "disarm trap" in quiet.actions()
    while at not in quiet.here.spent_traps:
        quiet.do("disarm trap")
    assert "disarm trap" not in quiet.actions()


def test_chests(quiet):
    x, y = quiet.pos
    quiet.floor.chests = {(x, y): Chest(0, x, y, 3, trap="blades", locked=True, difficulty=-200)}
    untrapped = Chest(1, x, y, 3, difficulty=-200)
    assert "disarm chest" in quiet.actions()
    assert quiet.open_chest()[0].kind == "locked"
    assert quiet.inspect_chest()[0].data["guess"] in ("blades", None, *("needle", "stunner", "alarm", "gas_bomb",
                                                                        "exploding", "teleporter"))
    while 0 not in quiet.here.safe_chests:
        quiet.disarm_chest()
    while 0 not in quiet.here.open_locks:
        quiet.pick_lock()
    gold = quiet.party.gold
    notes = quiet.open_chest()
    assert notes[0].kind == "loot" and notes[0].data["items"] and quiet.party.gold > gold
    assert "open chest" not in quiet.actions()
    # the menu must not tell a trapped chest from a harmless one
    trapped = quiet.actions()
    quiet.floor.chests = {(x, y): untrapped}
    harmless = quiet.actions()
    quiet.floor.chests = {(x, y): Chest(1, x, y, 3, trap="alarm", difficulty=-200)}
    assert quiet.actions() == harmless != trapped


@pytest.mark.parametrize("kind", ["healing", "mana", "vigor", "purity", "poison", "stupor"])
def test_fountains(quiet, kind):
    x, y = quiet.pos
    quiet.floor.fountains = {(x, y): Fountain(0, x, y, kind, 3)}
    m = quiet.members[4]
    m.hp = 2
    m.sp["divine"][0] = 0
    m.stamina = 5
    m.add_condition("poisoned", -1)
    assert next(f for f in quiet.view()["features"] if f["kind"] == "fountain")["effect"] is None
    quiet.drink(m)
    assert m.alive
    assert {"healing": m.hp == m.max_hp, "mana": m.sp["divine"][0] == m.sp["divine"][1], "vigor": m.stamina > 5,
            "purity": not m.has("poisoned"), "poison": m.has("poisoned"), "stupor": m.has("asleep")}[kind]
    assert next(f for f in quiet.view()["features"] if f["kind"] == "fountain")["effect"] == kind
    if kind in ("healing", "mana"):                      # known water is not wasted on somebody who lacks nothing
        assert quiet.drink(m)[0].kind == "nothing" and quiet.here.sips[0] == 1
    for _ in range(2):
        m.hp, m.sp["divine"][0] = 2, 0
        quiet.drink(m)
    assert quiet.drink(m)[0].kind == "dry" and "drink" not in quiet.actions()


def test_leave_come_back_and_save(world):
    town = next(s for s in dungeon_sites(world) if s.ruined is None)
    clock = GameClock()
    party = party_at(6)
    book = DungeonBook(world, None, clock)
    delve, _ = book.enter(town, party)
    autoplay(delve, max_steps=120)
    if delve.fight:
        delve.fight.run()
        delve.after_fight()
    data = json.loads(json.dumps(book.to_dict()))
    other = DungeonBook(world, None, clock)
    other.load(data, party)
    copy = other.delves[town.id]
    assert copy.view() == delve.view() and copy.to_dict() == delve.to_dict()
    again, notes = other.enter(town, party)
    assert again is copy and again.pos == again.dungeon.floor(1).up and again.over is None
    assert again.state[1].seen >= delve.state[1].seen and again.state[1].cleared <= delve.state[1].cleared


def test_camping_below(quiet):
    m = quiet.members[0]
    m.hp = 1
    before = quiet.clock.minutes
    quiet.do("camp")
    assert quiet.clock.minutes > before and m.hp > 1


# -------------------------------------------------------------------- balance
def test_uniques_and_bosses_are_harder_but_fair():
    def series(kind, tier, above=0, trials=60):          # fewer trials swing by 25 points either way
        wins = lost = 0
        for t in range(trials):
            party = party_at(tier + above, seed=t)
            rng = py_rng("dungeon-balance", kind, tier, t)
            from worldgen.rpg import Encounter
            hp = sum(m.hp for m in party.members)
            res = Encounter(party, spawn_pack(make_pack(rng, 0, 0, kind, tier, "lair"), rng), seed=t).run()
            wins += res.winner == "party"
            lost += 1 - sum(m.hp for m in party.members) / hp
        return wins / trials, lost / trials
    for tier in (3, 6, 9):                      # beyond that nobody fights in starting gear
        standard, boss = series(STANDARD, tier), series(BOSS, tier, above=3)      # the recommended level
        assert standard[0] >= 0.85
        assert boss[0] >= 0.4 and boss[1] > standard[1]


@pytest.mark.parametrize("variant", [TITAN, WARLORD, QUEEN])
def test_every_boss_variant_can_be_beaten_but_not_for_free(variant):
    """Two levels above the floor, in starting gear: far from a sure loss, and never as easy as a common pack."""
    for tier, least in ((3, 0.8), (7, 0.5)):
        wins = hurt = 0
        for t in range(36):
            party, rng = party_at(tier + 2, seed=t), py_rng("variant", variant, tier, t)
            boss = make_boss(rng, 0, 0, tier, sorted(THEMES)[t % len(THEMES)], variant)
            hp = sum(m.hp for m in party.members)
            wins += Encounter(party, spawn_pack(boss, rng), seed=t).run().winner == "party"
            hurt += 1 - sum(m.hp for m in party.members) / hp
        assert wins / 36 >= least and hurt / 36 > 0.1, (variant, tier, wins / 36, hurt / 36)


def test_an_experienced_party_can_finish_a_dungeon():
    """About half of the parties come back from the last boss (32 of 64 measured), so a small sample says little."""
    done = 0
    for seed in range(32):
        delve = Delve(generate_dungeon(200 + seed, 1, 3), party_at(7, seed), clock=GameClock(), seed=seed)
        notes = autoplay(delve)
        assert delve.over in ("left", "defeat") and delve.fight is None
        done += any(n.kind == "boss_slain" for n in notes) and delve.over == "left"
    assert done >= 10


# ------------------------------------------------------- skills, classes, spells
def chest_here(delve, **kw):
    x, y = delve.pos
    delve.floor.chests = {(x, y): Chest(0, x, y, 3, **{"difficulty": 45, **kw})}
    return delve.floor.chests[(x, y)]


def member(delve, cls):
    return next(m for m in delve.members if m.cls.key == cls)


@pytest.mark.parametrize("action", ["inspect chest", "disarm chest", "pick lock"])
def test_class_and_skill_decide_who_opens_a_chest(quiet, action):
    chest_here(quiet, trap="blades", locked=True)
    odds = {o["who"]: o["chance"] for o in quiet.odds(action)}
    assert quiet.odds(action)[0]["who"] == "Pip" and quiet.odds(action)[0]["skill"] == "skulduggery"
    assert odds["Pip"] >= odds["Brenna"] + 30                   # a thief against a fighter of the same level
    thief = member(quiet, "thief")
    before = odds["Pip"]
    thief.skills["skulduggery"] -= 10
    assert before - quiet.odds(action)[0]["chance"] == 10       # a point of skill is a percent


def test_thief_and_ranger_notice_traps_before_they_go_off():
    def noticed(specs, n=120):
        hits = 0
        for t in range(n):
            d = generate_dungeon(11, 1, 3)
            delve = Delve(d, create_party(specs, seed=1), seed=t)
            f = delve.floor
            x, y = delve.pos = f.rooms[0].center
            f.packs, f.wandering, f.traps = {}, [], {(x + 1, y): Trap("dart", x + 1, y, 45)}
            hits += delve.move(1, 0)[0].kind == "trap_found"
        return hits / n
    plain = noticed([("A", "dwarf", "fighter"), ("B", "dwarf", "fighter")])
    assert noticed([("A", "dwarf", "fighter"), ("P", "hobbit", "thief")]) > plain + 0.15
    assert noticed([("A", "dwarf", "fighter"), ("Y", "elf", "ranger")]) > plain + 0.15


def test_only_a_clumsy_hand_sets_the_trap_off(quiet):
    def fumbles(m, n=150):
        out = 0
        for _ in range(n):
            quiet.here.safe_chests.clear()
            chest_here(quiet, trap="blades")
            out += quiet.disarm_chest(m)[0].kind == "fumble"
            for o in quiet.members:
                o.hp = o.max_hp
        return out / n
    thief = member(quiet, "thief")
    thief.skills["skulduggery"] = 40
    assert fumbles(member(quiet, "fighter")) > 0.25 and fumbles(thief) < 0.05


def caster(quiet, cls, *spells):
    m = member(quiet, cls)
    for k in spells:
        m.learn_spell(k, force=True)
    for pool in m.sp.values():
        pool[:] = [200, 200]
    return m


def test_knock_knock_opens_locks(quiet):
    mage = caster(quiet, "mage", "knock_knock")
    c = chest_here(quiet, locked=True, trap="needle")
    assert next(s for s in quiet.spells() if s["spell"] == "knock_knock")["useful"]
    for _ in range(20):
        quiet.cast(mage, "knock_knock")
        if c.id in quiet.here.open_locks:
            break
    assert c.id in quiet.here.open_locks and c.id not in quiet.here.safe_chests      # the trap is still there
    x, y = quiet.pos
    quiet.floor.chests = {}
    row = quiet.floor.grid[y - 1]
    quiet.floor.grid[y - 1] = row[:x] + LOCKED + row[x + 1:]
    for _ in range(20):
        quiet.cast(mage, "knock_knock")
    assert quiet.passable(x, y - 1)


def test_divine_trap_never_lies(quiet):
    priest = caster(quiet, "priest", "divine_trap")
    for trap in ("stunner", None):
        quiet.here.divined.clear()
        c = chest_here(quiet, trap=trap)
        for _ in range(20):
            notes = quiet.cast(priest, "divine_trap")
            if notes[-1].kind == "inspected":
                break
        assert notes[-1].data["guess"] == trap and quiet.here.inspected[c.id] == trap
        assert all(quiet.inspect_chest(member(quiet, "fighter"))[0].data["guess"] == trap for _ in range(20))


def test_detect_secret_and_levitate(quiet):
    mage = caster(quiet, "mage", "detect_secret", "levitate")
    x, y = quiet.pos
    quiet.floor.traps = {(x + 1, y): Trap("pit", x + 1, y, 1000)}
    assert "trap_found" in [n.kind for n in quiet.cast(mage, "detect_secret")]
    assert "floating" in [n.kind for n in quiet.cast(mage, "levitate")]
    assert "floated" in [n.kind for n in quiet.move(1, 0)]
    assert all(m.hp == m.max_hp for m in quiet.members) and (x + 1, y) not in quiet.here.spent_traps


# ------------------------------------------------------- the first floor
def test_first_floor_has_smaller_packs_of_the_same_level():
    for kind in (STANDARD, HORDE):
        full = [make_pack(py_rng("p", t), 0, 0, kind, 2, "lair") for t in range(200)]
        small = [make_pack(py_rng("p", t), 0, 0, kind, 2, "lair", 0.6) for t in range(200)]
        assert [p.level for p in full] == [p.level for p in small]
        share = sum(p.groups[0][2] for p in small) / sum(p.groups[0][2] for p in full)
        assert 0.5 <= share <= 0.8, (kind, share)


def test_sign_at_the_entrance(world):
    town = next(s for s in dungeon_sites(world) if s.ruined is None and s.kind == "capital")
    frontier = Frontier(world, None, GameClock())
    book = DungeonBook(world, frontier, frontier.clock)
    frontier.start(*book.entrance(town))
    sign = book.sign(town, party_at(1))
    assert "recommended from level 2" in sign["text"] and not sign["ready"] and not sign["visited"]
    assert book.sign(town, party_at(2))["ready"]
    book.enter(town, party_at(2))
    assert book.sign(town)["visited"]


def test_every_stair_names_the_level_below(quiet):
    d = quiet.dungeon
    assert [d.recommended(f.depth) for f in d.floors] == [2, 4, 6]          # tiers 2, 3 and 4, the last with a boss
    assert quiet.stair_sign() is None
    walk(quiet, quiet.floor.down)
    sign = quiet.stair_sign()
    assert sign["depth"] == 2 and "recommended from level 4" in sign["text"] and not sign["ready"]     # a level 3 party
    assert next(f for f in quiet.view()["features"] if f["kind"] == "stair_down")["sign"] == sign
    off = next(step for step in DIRECTIONS.values() if quiet.passable(quiet.pos[0] + step[0], quiet.pos[1] + step[1]))
    assert any("recommended from level 4" in n.text for n in quiet.move(*off) + quiet.move(-off[0], -off[1]))    # the log has it too
    quiet.descend()
    quiet.pos = quiet.floor.down
    assert quiet.stair_sign()["boss"]
    quiet.depth = 3
    assert quiet.stair_sign() is None


@pytest.mark.parametrize("depth", [1, 2, 3])
def test_the_recommended_level_is_enough(depth):
    dead = 0
    for t in range(10):
        dungeon = generate_dungeon(700 + t, 1, 3)
        delve = Delve(dungeon, party_at(dungeon.recommended(depth), t), clock=GameClock(), seed=t)
        delve.depth = depth
        delve.pos = delve.prev = delve.floor.up
        delve.ascend = lambda delve=delve: setattr(delve, "over", "left") or []
        autoplay(delve, floors=depth, turn_back=9, max_steps=2500)
        dead += 6 - len(delve.alive)
    assert dead / 10 <= 2


def test_bosses_and_unique_monsters_do_not_die_of_one_blow():
    from worldgen.dungeon.delve import monster_template
    assert not monster_template("wolf", 5).deathless
    assert monster_template("wolf", 5, solo=True).deathless and monster_template("wolf", 5, solo=True, boss=True).deathless


# ------------------------------------------------------------------ trials
def test_every_legend_has_its_trials(world):
    from worldgen.dungeon import dungeon_sites, trial_site, trials
    from worldgen.rpg import LEGENDS
    sites = {s.id for s in dungeon_sites(world)}
    for skill in LEGENDS:
        for tier in ("legendary", "divine"):
            assert trial_site(world, skill, tier).id in sites
    sid, held = next(iter(trials(world).items()))
    assert world.dungeon(sid).trials == held


def seeker(level):
    from worldgen.rpg import GRANDMASTER
    party = party_at(level)
    m = party.members[0]
    m.path, m.skills["sword"], m.tiers["sword"], m.insights = "blade", 100, GRANDMASTER, set()
    return party, m


def in_the_last_hall(party):
    d = generate_dungeon(5, 1, 3)
    d.trials = {"legendary": ("sword",), "divine": ("sword",)}
    delve = Delve(d, party, clock=GameClock())
    delve.depth = d.depth
    f = delve.floor
    delve.pos = delve.prev = f.rooms[f.boss].center
    return delve, f


def test_a_grandmaster_meditates_where_the_boss_fell():
    party, m = seeker(20)
    delve, f = in_the_last_hall(party)
    assert "meditate" not in delve.actions()                # the boss still lives
    delve.here.cleared.add(f.boss)
    assert "meditate" in delve.actions()
    assert [n.kind for n in delve.do("meditate")] == ["insight"]
    assert "legendary:sword" in m.insights and "meditate" not in delve.actions()


def test_a_legend_must_beat_the_spirit():
    from worldgen.rpg import LEGENDARY
    party, m = seeker(30)
    m.tiers["sword"] = LEGENDARY
    delve, f = in_the_last_hall(party)
    delve.here.cleared.add(f.boss)
    delve.do("meditate")
    spirit = delve.fight.monsters.groups[-1][0]              # behind its echoes
    assert spirit.level == max(x.level for x in party.members) + 3 and spirit.deathless
    delve.fight.winner = "fled"
    delve.after_fight()
    assert not m.insights and "meditate" in delve.actions()     # may be tried again
    delve.do("meditate")
    delve.fight.winner = "party"
    assert "insight" in [n.kind for n in delve.after_fight()]
    assert "divine:sword" in m.insights and "meditate" not in delve.actions()


# ------------------------------------------------------- boss variants, themes
def boss_fight(variant, tier=6, theme="hive", gifts=None, level=8):
    rng = py_rng("boss-fight", variant, tier, theme)
    pack = make_boss(rng, 0, 0, tier, theme, variant)
    if gifts is not None:
        pack.gifts = gifts
    return pack, Encounter(party_at(level), spawn_pack(pack, rng), seed=1)


def test_a_titan_stands_alone_and_acts_more_than_once():
    pack, fight = boss_fight(TITAN)
    boss, = fight.monsters.actors
    assert pack.level == 9 and boss.template.actions == 3 and boss.deathless
    plain = monster_template(pack.groups[0][0], 9, solo=True)
    assert boss.template.hp.mean > 1.5 * plain.hp.mean
    assert spawn_pack(make_boss(random.Random(1), 0, 0, 2, "hive", TITAN), random.Random(1))[0][0].template.actions == 2


def test_warlords_have_named_lieutenants_and_stand_behind_them():
    for seed in range(12):
        pack = make_boss(random.Random(seed), 0, 0, 6, "warren", WARLORD)
        groups = spawn_pack(pack, random.Random(seed))
        boss = groups[-1][0]
        assert boss.name == pack.name.split(",")[0] and boss.level == 8 and len(groups) <= 4
        aides = [g[0] for g in groups[: len(pack.lieutenants)]]
        assert aides and all(a.deathless and len({a.name for a in aides}) == len(aides) for a in aides)
        assert all(p.reach >= R.LONG for p in boss.attack_profiles())      # it is not idle behind them


def test_a_queen_calls_her_brood_until_she_falls():
    pack, fight = boss_fight(QUEEN, gifts=("brood",))
    assert "queen of the" in pack.name
    queen, swarm = fight.monsters.groups[-1][0], fight.monsters.groups[0]
    assert sum(len(g) for g in fight.monsters.groups) >= 8 and all(m.level < 6 for g in fight.monsters.groups[:-1] for m in g)
    assert fight._command_for(queen) is None                                # enough of them
    for g in fight.monsters.groups[:-1]:
        for m in g:
            m.die()
    assert fight._command_for(queen) == "brood"
    fight._ev = []
    fight._act(queen, Rally("brood"))
    born = [m for m in fight.monsters.standing if m is not queen]
    assert len(born) == 3 and all(m.summoned for m in born)                 # no experience to farm
    for _ in range(5):
        for m in fight.monsters.standing:
            if m is not queen:
                m.die()
        if fight._command_for(queen):
            fight._act(queen, Rally("brood"))
    assert fight._command_for(queen) is None                                # three calls, no more


def test_commands_help_the_followers_need_a_voice_and_end_with_the_leader():
    _, fight = boss_fight(WARLORD, theme="warren", gifts=("fury",))
    boss = fight.monsters.groups[-1][0]
    mates = [m for m in fight.monsters.standing if m is not boss]
    mates[0].add_condition(R.ASLEEP, 5)
    fight._ev = []
    boss.add_condition(R.SILENCED, 5)
    assert fight._command_for(boss) is None
    fight._act(boss, Rally("fury"))
    assert not any(m.has(R.EMPOWERED) for m in mates)
    boss.cure(R.SILENCED)
    fight._act(boss, Rally("fury"))
    assert all(m.has(R.EMPOWERED) for m in mates) and not boss.has(R.EMPOWERED) and not mates[0].has(R.ASLEEP)
    boss.die()
    fight._end_of_round()
    assert not any(m.has(R.EMPOWERED) for m in mates)
    assert {"rally", "lose_heart"} <= {e.kind for e in fight._ev}


def test_a_charmed_leader_gives_no_commands():
    _, fight = boss_fight(QUEEN, gifts=("brood",))
    queen = fight.monsters.groups[-1][0]
    queen.conditions[R.CHARMED] = queen.conditions.get(R.CHARMED) or Condition(5, 1)
    fight._ev = []
    before = len(fight.monsters.actors) + len(fight.party.actors)
    assert fight._command_for(queen) is None
    fight._act(queen, Rally("brood"))
    assert len(fight.monsters.actors) + len(fight.party.actors) == before


def test_a_dungeon_is_peopled_by_its_theme():
    for theme in THEMES:
        d = generate_dungeon(11, 1, 9, theme)
        packs = [p for f in d.floors for p in list(f.packs.values()) + f.wandering]
        assert {g[0] for p in packs for g in p.groups} <= set(THEMES[theme].roster), theme
        first = {g[0] for p in d.floors[0].packs.values() for g in p.groups}
        last = {g[0] for p in d.floors[8].packs.values() for g in p.groups}
        assert max(fauna.BY_KEY[k].level for k in first) < max(fauna.BY_KEY[k].level for k in last), theme
        assert {b.variant for b in d.bosses} <= {TITAN, WARLORD, QUEEN}


def test_every_theme_reaches_from_the_first_floor_to_the_highest_levels():
    for t in THEMES.values():
        levels = [c.level for c in t.species]
        assert min(levels) <= 2 and max(levels) >= 18, t.key
        assert all(b - a <= 4 for a, b in zip(levels, levels[1:])), t.key
    for tier in (1, 21, 26, 40):                    # deeper than any species is strong: used to fail
        for kind in (STANDARD, HORDE, UNIQUE, BOSS):
            assert make_pack(random.Random(tier), 0, 0, kind, tier, "magma").groups


def test_what_is_made_of_fire_fears_the_cold():
    lizard, wyrm = monster_template("magma_lizard", 6), monster_template("frost_wyrm", 17)
    assert lizard.resist["fire"] > 60 > 0 > lizard.resist["water"]
    assert wyrm.resist["water"] > 60 > wyrm.resist["fire"]
    assert next(a for a in wyrm.attacks if a.area).realm == "water"


def test_the_land_and_its_history_choose_the_theme(world):
    themes = {s.id: theme_of(world, s) for s in dungeon_sites(world)}
    assert len(set(themes.values())) >= 4 and themes == {s.id: theme_of(world, s) for s in dungeon_sites(world)}
    site = dungeon_sites(world)[0]
    assert world.dungeon(site.id).theme == themes[site.id]
    sign = DungeonBook(world).sign(site)
    assert THEMES[sign["theme"]].name in sign["text"]


# ------------------------------------------------------- old saves, the door of a boss, retreat
def test_a_save_from_before_the_themes_keeps_the_map_and_restocks_the_floors():
    d = generate_dungeon(5, 1, 3)
    old = Delve(d, party_at(4), seed=1)
    old.enter()
    for depth in (1, 3):
        st = old.state[depth]
        st.seen |= {(1, 1), (2, 1)}
        st.known_traps.add((0, 0))                      # where no trap lies any more
        st.cleared |= {r.id for r in d.floor(depth).rooms}
        st.opened |= {0, 1, 2}
        st.inspected[0], st.sips[0] = "needle", 3
    data = json.loads(json.dumps(old.to_dict()))
    assert Delve(d, party_at(4)).load(data).here.cleared == old.here.cleared        # this version's own save: untouched
    Delve(d, party_at(4)).load(data).view()             # even a trap that is not there breaks nothing
    del data["contents"]
    new = Delve(d, party_at(4)).load(data)
    new.view()
    st, boss = new.state[1], d.floor(3).boss
    assert {(1, 1), (2, 1)} <= st.seen and not (st.known_traps or st.opened or st.inspected or st.sips)
    assert st.cleared <= {d.floor(1).room_of(*new.pos).id}                          # nothing springs up around the party
    assert new.state[3].cleared == {boss}
    hoard = {c.id for at, c in d.floor(3).chests.items() if d.floor(3).rooms[boss].inside(*at)}
    assert hoard and new.state[3].opened == hoard


def at_the_boss_door(level):
    delve = Delve(generate_dungeon(5, 1, 3), party_at(level), clock=GameClock(), seed=2)
    delve.enter()
    delve.depth = 3
    f, hall = delve.floor, delve.floor.rooms[delve.floor.boss]
    f.traps = {}
    x, y = next((x, y) for x, y in hall.tiles() for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))
                if delve.passable(x + dx, y + dy) and not hall.inside(x + dx, y + dy))
    step = next((-dx, -dy) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))
                if delve.passable(x + dx, y + dy) and not hall.inside(x + dx, y + dy))
    delve.pos = delve.prev = (x - step[0], y - step[1])
    return delve, step


def test_the_party_is_warned_once_at_the_door_of_a_boss():
    delve, step = at_the_boss_door(3)
    before = delve.pos
    note, = delve.move(*step)
    assert note.kind == "boss_door" and not note.data["ready"] and "level 6" in note.text
    assert delve.pos == before and delve.fight is None
    delve = Delve(delve.dungeon, delve.party, clock=delve.clock).load(json.loads(json.dumps(delve.to_dict())))
    assert "encounter" in [n.kind for n in delve.move(*step)] and delve.fight is not None
    assert at_the_boss_door(8)[0].move(*step)[0].data["ready"]


def test_a_party_can_withdraw_from_a_boss():
    away = 0
    for seed in range(20):
        delve, step = at_the_boss_door(5)
        door = delve.pos
        delve.move(*step)
        delve.move(*step)
        delve.fight.rng.seed(seed)
        delve.fight.round({m: Flee() for m in delve.alive})
        if delve.fight.winner == "fled":
            away += 1
            assert [n.kind for n in delve.after_fight()] == ["fled"]
            assert delve.pos == door and delve.floor.boss not in delve.here.cleared
    assert away >= 17


def fled_from(delve, *groups):
    """The party has just run from a pack of these in a room of the first floor."""
    room = next(r for r in delve.floor.rooms[1:] if r.id not in delve.floor.packs)
    pack = Pack(77, room.id, STANDARD, list(groups))
    delve.floor.packs[room.id] = pack
    delve._start_fight(pack)
    for g in delve.fight.monsters.groups:
        g[0].hp, g[0].conditions["dead"] = 0, Condition("dead", 0)      # one of each group is dead, the others are hurt
        for t in g[1:]:
            t.hp = max(1, t.max_hp // 2)
    delve.fight.winner = "fled"
    return pack, delve.after_fight()


def test_hunters_come_after_the_party_in_a_dungeon(quiet):
    pack, notes = fled_from(quiet, ("wolf", 3, 4), ("skeleton", 3, 3))
    assert [n.kind for n in notes] == ["fled", "hunted"] and quiet.fight is None
    quiet = Delve(quiet.dungeon, quiet.party, clock=quiet.clock).load(json.loads(json.dumps(quiet.to_dict())))
    assert quiet.hunt["left"][1] == [] and len(quiet.hunt["left"][0]) == 3
    minutes = quiet.clock.minutes
    assert "encounter" in [n.kind for n in quiet.camp()] and quiet.clock.minutes == minutes      # no camping with them about
    wolves = [t for g in quiet.fight.monsters.groups for t in g]
    assert len(wolves) == 3 and all(t.template.key == "wolf" and t.hp < t.max_hp for t in wolves)
    quiet.fight.winner = "party"
    quiet.after_fight()
    assert quiet.hunt is None and pack.room in quiet.here.cleared


def test_standing_still_lets_the_hunters_catch_up(quiet):
    fled_from(quiet, ("wolf", 3, 3))
    quiet.hunt["pace"] = 1.0
    here = quiet.pos
    steps = [d for d in DIRECTIONS.values() if quiet.passable(here[0] + d[0], here[1] + d[1])][0]
    assert not any(n.kind == "encounter" for n in quiet.move(*steps))
    quiet.search()
    assert "encounter" in [n.kind for n in quiet.move(-steps[0], -steps[1])]


def test_only_hunters_leave_their_room(quiet):
    _pack, notes = fled_from(quiet, ("clay_man", 4, 3))
    assert [n.kind for n in notes] == ["fled"] and quiet.hunt is None


# ------------------------------------------------------- portals, restarts, bosses that return
def slay(delve, depth):
    """The boss of a floor falls, as after a won fight."""
    delve.depth = depth
    delve.fight_pack = delve.floor.packs[delve.floor.boss]
    delve.fight = Encounter(delve.party, spawn_pack(delve.fight_pack, delve.rng), rng=random.Random(1))
    delve.fight.winner = "party"
    delve.pos = delve.prev = delve.floor.down or delve.floor.gate
    return delve.after_fight()


def deep_delve(floors=9, party=None):
    delve = Delve(generate_dungeon(5, 1, floors), party or party_at(8), clock=GameClock(), seed=2)
    delve.enter()
    return delve


def test_a_portal_opens_behind_a_slain_boss_and_the_party_comes_back_there():
    delve = deep_delve()
    assert delve.portal is None and "portal" in [n.kind for n in slay(delve, 3)]
    assert "descend" in delve.actions() and delve.do("descend")
    assert delve.depth == 4 and delve.pos == delve.floor.up and "ascend" in delve.actions()     # the way up is still open
    walk(delve, delve.portal)
    assert delve.do("portal")[0].kind == "exit" and delve.over == "left"
    delve.enter()
    assert (delve.depth, delve.pos) == (4, delve.portal) and "ascend" not in delve.actions()
    assert [f["kind"] for f in delve.view()["features"] if (f["x"], f["y"]) == delve.pos] == ["portal"]
    walk(delve, delve.floor.up)
    assert "ascend" not in delve.actions() and delve.ascend()[0].kind == "sealed" and delve.depth == 4
    slay(delve, 6)
    delve.do("descend")
    walk(delve, delve.portal)
    assert delve.depth == 7 and delve.do("portal")[0].kind == "exit" and delve.enter() and delve.depth == 7


@pytest.mark.parametrize("end", ["left", "defeat"])
def test_without_the_boss_the_party_starts_at_the_top_and_rooms_fill_after_an_hour_per_tier(end):
    delve = deep_delve()
    delve.dungeon.danger = 3
    for depth in (1, 2):
        st = delve.state[depth]
        st.cleared |= set(delve.dungeon.floor(depth).packs)
        st.slain_at = {r: delve.clock.minutes + 60 * (depth - 1) for r in st.cleared}       # floor 2 an hour later
    delve.here.warned.add(1)
    delve.depth, delve.over = 2, end
    delve.clock.advance(179)
    assert "refilled" not in [n.kind for n in delve.enter()]
    assert delve.depth == 1 and delve.here.cleared == set(delve.floor.packs)                # the top again, but empty
    assert not delve.here.warned
    delve.over = end
    delve.clock.advance(1)
    assert "refilled" in [n.kind for n in delve.enter()] and not delve.here.cleared
    delve.pos = delve.floor.down
    delve.do("descend")
    assert delve.depth == 2 and delve.here.cleared == set(delve.floor.packs)
    delve.clock.advance(600)
    assert delve.here.cleared == set(delve.floor.packs)                                     # not while the party stays


def test_a_beaten_dungeon_leads_to_its_last_hall_and_no_further():
    delve = deep_delve(3)
    slay(delve, 3)
    assert delve.pos == delve.portal and "portal" in delve.actions()
    delve.do("portal")
    delve.enter()
    hall = delve.floor.rooms[delve.floor.boss]
    assert delve.depth == 3 and hall.inside(*delve.pos) and delve.view() and delve.text()
    for _ in range(12):
        delve.move(1, 0)
    assert hall.inside(*delve.pos) and delve.fight is None
    x, y = next((x, y) for x, y in hall.tiles() if delve.passable(x + 1, y) and not hall.inside(x + 1, y)
                or delve.passable(x - 1, y) and not hall.inside(x - 1, y) or delve.passable(x, y + 1) and not hall.inside(x, y + 1)
                or delve.passable(x, y - 1) and not hall.inside(x, y - 1))
    out = [(dx, dy) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)) if delve.passable(x + dx, y + dy) and not hall.inside(x + dx, y + dy)]
    delve.pos = (x, y)
    assert delve.move(*out[0])[0].kind == "sealed" and delve.pos == (x, y)


def test_a_boss_returns_after_its_tier_in_weeks_but_not_for_those_who_beat_it():
    winners, others = party_at(8), party_at(8, seed=1)
    winners.key, others.key = "winners", "others"
    delve = deep_delve(6, winners)
    delve.dungeon.danger = 3
    boss = delve.dungeon.floor(3).boss
    slay(delve, 3)
    delve.over, delve.party = "left", others
    delve.clock.advance(20 * 24 * 60)
    delve.enter()
    assert delve.depth == 1 and delve.beaten == 0 and boss in delve.state[3].cleared        # still dead: a free way for others
    delve.clock.advance(2 * 24 * 60)
    delve.party = winners
    delve.enter()
    assert delve.depth == 4 and boss in delve.state[3].cleared
    delve.party = others
    delve.enter()
    assert delve.depth == 1
    delve.depth, delve.pos = 2, delve.dungeon.floor(2).down
    delve.do("descend")
    assert delve.depth == 3 and boss not in delve.state[3].cleared
    f = delve.dungeon.floor(3)
    assert not delve.state[3].opened & {c.id for at, c in f.chests.items() if f.rooms[boss].inside(*at)}
    slay(delve, 3)
    assert delve.passages == {"winners": 3, "others": 3}


def test_trials_stay_in_reach_through_the_portal():
    party, m = seeker(20)
    delve, f = in_the_last_hall(party)
    slay(delve, 3)
    delve.over = "left"
    delve.clock.advance(400 * 24 * 60)
    delve.enter()
    assert "meditate" in delve.actions()
    assert [n.kind for n in delve.do("meditate")] == ["insight"]
    from worldgen.rpg import LEGENDARY
    party, m = seeker(30)
    m.tiers["sword"] = LEGENDARY
    delve, f = in_the_last_hall(party)
    slay(delve, 3)
    delve.over = "left"
    delve.enter()
    assert "meditate" in delve.actions() and delve.do("meditate")[0].kind == "trial" and delve.fight is not None
    delve.fight.winner = "fled"
    delve.after_fight()
    assert "meditate" in delve.actions() and "portal" in delve.actions()


def test_passages_are_saved_and_older_saves_count_their_slain_bosses():
    delve = deep_delve()
    slay(delve, 3)
    delve.over = "left"
    delve.enter()
    data = json.loads(json.dumps(delve.to_dict()))
    new = Delve(delve.dungeon, delve.party, clock=delve.clock).load(data)
    assert new.beaten == new.closed == 3 and "ascend" not in new.actions()
    del data["passages"], data["closed"]
    old = Delve(delve.dungeon, delve.party, clock=delve.clock).load(data)
    old.pos = old.floor.up
    assert old.beaten == 3 and old.closed == 0 and "ascend" in old.actions()        # this visit goes on as it began
    old.over = "left"
    old.enter()
    assert old.depth == 4 and old.closed == 3


def test_the_sign_at_the_entrance_knows_how_far_the_party_is(world):
    book = DungeonBook(world, clock=GameClock())
    site = next(s for s in dungeon_sites(world) if world.dungeon(s.id).depth == 3)
    party = party_at(8)
    delve, _ = book.enter(site, party)
    assert book.sign(site, party)["beaten"] == 0
    slay(delve, 3)
    sign = book.sign(site, party)
    assert sign["done"] and sign["ready"] and sign["bosses_slain"] == 1 and "portal" in sign["text"]


def test_packs_fit_the_size_of_the_party():
    from worldgen.dungeon.delve import pack_scale
    full = [pack_scale(n) for n in range(1, 7)]
    assert full == sorted(full) and full[5] == 1.0 and full[0] == pytest.approx(1 / 6)
    assert all(6 * s / n > 1.05 for n, s in enumerate(full, 1) if 1 < n < 6)          # more experience for each than among six
    assert pack_scale(3, 6) == pytest.approx(0.5) and pack_scale(1, 2) == pytest.approx(full[1] / 2)     # the fallen count for nothing
    pack = make_pack(random.Random(3), 0, 0, STANDARD, 5, "lair")
    heads = [sum(len(g) for g in spawn_pack(pack, random.Random(1), n)) for n in range(1, 7)]
    assert heads == sorted(heads) and heads[0] >= 1


def test_the_stair_of_a_ruin_stands_clear_of_its_walls():
    from worldgen.dungeon.gen import dungeon_sites, entrance_of
    for seed in (1, 2):
        world = generate_world(WorldConfig.preset("smaller", seed=seed))
        for site in dungeon_sites(world):
            x, y = entrance_of(world, site)
            assert not [s for s in world.structures(site.id) if s.level == 0 and s.kind in ("building", "wall") and s.covers(x, y)], site.name


def test_every_theme_has_a_spirit_and_large_worlds_have_trials_nearby(world):
    from types import SimpleNamespace
    from worldgen.dungeon import trial_site, trials as all_trials
    from worldgen.dungeon.trials import SPIRITS, copies
    assert set(SPIRITS) == set(THEMES)
    size = lambda n: SimpleNamespace(config=SimpleNamespace(width=n, height=n))
    assert [copies(size(n)) for n in (17, 33, 65, 129, 257)] == [1, 1, 1, 1, 4]
    a, b = world.sites[0], world.sites[-1]
    known = all_trials(world)
    world._trials = {a.id: {"divine": ("sword",)}, b.id: {"divine": ("sword",)}}
    try:
        assert trial_site(world, "sword", "divine", (a.x, a.y)) is a and trial_site(world, "sword", "divine", (b.x, b.y)) is b
        assert trial_site(world, "sword", "divine") is a and trial_site(world, "sword", "legendary", (0, 0)) is None
    finally:
        world._trials = known
    assert all_trials(world) is known


def test_without_a_light_a_party_sees_only_the_next_step(world):
    site = dungeon_sites(world)[0]
    
    def seen(race, lit):
        party = Party([create_character("Ling", race, "fighter", seed=1)])
        party.lit = lit
        d = Delve(world.dungeon(site.id), party, seed=3)
        d.enter()
        return len(d.here.seen), d
    lit, dim, dwarf = seen("human", True), seen("human", False), seen("dwarf", False)
    assert dim[0] < lit[0] == dwarf[0]
    dim[1].party.lit = True
    dim[1].look()
    assert len(dim[1].here.seen) == lit[0] and dim[1]._wander_chance > dwarf[1]._wander_chance
