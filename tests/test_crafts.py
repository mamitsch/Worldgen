"""Gathering and the crafts: materials, made gear, recipes, work, dungeon nodes, the crafting screen."""
import json
import os
import random

import pytest

from worldgen import WorldConfig, generate_world, rpg
from worldgen.data import flora
from worldgen.data import materials as M
from worldgen.data.reagents import GRADES, HERB_OF, MATERIALS, ORE_OF, grade_at, of_grade
from worldgen.play import GameClock, gather
from worldgen.play.shops import MAX_ITEM_LEVEL, is_staple, shop_kind_of
from worldgen.rpg import crafts, forge
from worldgen.rpg.loot import random_item, roll_loot, treasure_chest


@pytest.fixture(scope="module")
def world():
    return generate_world(WorldConfig.preset("pocket", seed=7))


def mean(d):
    return d.n * (d.sides + 1) / 2 + d.bonus


@pytest.fixture(autouse=True)
def saves(tmp_path, monkeypatch):
    monkeypatch.setenv("WORLDGEN_SAVES", str(tmp_path / "saves"))


def party(level=1):
    p = rpg.create_party([("Brenna", "dwarf", "fighter"), ("Sil", "elf", "mage"), ("Ana", "human", "alchemist")], seed=3)
    for m in p.members:
        m.rise_to(level)
    return p


def give(p, r, times=1):
    for key, n in r.needs:
        p.members[0].give(key if key not in crafts.GROUPS else crafts._serves(key)[0], n * times)


# ---------------------------------------------------------------- materials
def test_the_world_yields_materials():
    keys = {m.key for m in MATERIALS}
    assert set(ORE_OF) <= set(M.BY_KEY) and {k for ores in ORE_OF.values() for k in ores} <= keys
    assert {k for _, k in HERB_OF} <= keys and all(gather.material_of(s.key) in keys | {None} for s in flora.FLORA)
    assert gather.material_of("fern") is None and gather.material_of("oak") == "wood" and gather.material_of("valley_herb") == "healing_herb"
    for grade in range(1, len(GRADES) + 1):
        assert all(of_grade(f, grade) in keys for f in ("ore", "hide", "herb", "essence"))
    assert [grade_at(v) for v in (1, 13, 14, 30, 50)] == [1, 1, 2, 4, 6]
    assert {k for r in crafts.RECIPES.values() for k, _ in r.needs} <= keys | set(crafts.GROUPS)


# ---------------------------------------------------------------- made gear
def test_made_gear_is_known_by_its_key():
    it = rpg.ITEM_BY_KEY["long_sword~g3~q2~e4~rmight2"]
    plain = rpg.ITEM_BY_KEY["long_sword"]
    assert it is rpg.ITEM_BY_KEY[it.key] and it.base == "long_sword" and it.skill == plain.skill and it.level > 20
    assert mean(it.damage) > mean(plain.damage) and it.bonus == 4 and dict(it.mods)["str"] == 2
    assert forge.parts(it) == forge.Parts("long_sword", 3, 2, 4, "might", 2)
    assert forge.remake(plain, plus=3).key == "long_sword_plus3"              # what the catalogue has stays what it is
    for wrong in ("long_sword~g9", "long_sword~x1", "no_such_thing", "arrow~g2", "long_sword~g1"):
        assert wrong not in rpg.ITEM_BY_KEY


def test_every_recipe_makes_something_and_better_gear_is_better():
    for r in crafts.RECIPES.values():
        assert r.needs and all(n > 0 for _, n in r.needs) and 1 <= r.level <= 48 and r.minutes > 0, r.key
        assert r.change or r.item.key == r.makes
    for base in ("plate_mail", "leather_cuirass", "robes", "long_sword", "long_bow", "tower_shield"):
        made = [r.item for r in crafts.RECIPES.values() if r.gear and r.key.split(":")[1] == base]
        made.sort(key=lambda i: forge.parts(i).grade)
        assert len(made) == 6 and [i.value for i in made] == sorted(i.value for i in made)
        power = [mean(i.damage) if i.damage and i.kind == "weapon" else i.ac for i in made]
        assert power == sorted(power) and power[-1] > power[0]


# --------------------------------------------------------------------- work
def test_crafting_uses_materials_and_teaches():
    p, rng = party(), random.Random(1)
    b, r = p.members[0], crafts.recipe("smithing:short_sword:1")
    with pytest.raises(ValueError, match="lacks"):
        crafts.craft(p, b, r, rng)
    give(p, r, 40)
    with pytest.raises(ValueError, match="forge"):
        crafts.craft(p, b, r, rng, forge=False)
    before, had = b.skill("smithing"), crafts.held(p, "iron_ore")
    work = crafts.craft(p, b, r, rng)
    assert work.ok and work.item.base in ("", "short_sword") and crafts.held(p, "iron_ore") == had - dict(r.needs)["iron_ore"]
    assert any(work.item in m.inventory for m in p.members)
    for _ in range(30):
        crafts.craft(p, b, r, rng)
    assert before < b.skill("smithing") < 25                                  # easy work stops teaching


def test_failure_costs_half_and_spares_the_piece():
    p = party()
    sil, r = p.members[1], crafts.recipe("enchanting:plus:1")
    sil.skills["enchanting"] = 0
    give(p, r, 60)
    sword, results = p.members[0].equipment["weapon"], []
    rng = random.Random(4)
    while True:
        had = crafts.held(p, "arcane_dust")
        work = crafts.craft(p, sil, r, rng, crafts.Target(p.members[0], p.members[0].equipment["weapon"], "weapon"))
        results.append(work.ok)
        if work.ok:
            break
        assert p.members[0].equipment["weapon"] is sword and had - crafts.held(p, "arcane_dust") == 1
        sil.skills["enchanting"] = 0
    assert p.members[0].equipment["weapon"].bonus == 1 and p.members[0].equipment["weapon"].base == sword.key


def test_nobody_works_far_above_their_level():
    p = party(10)
    b, r = p.members[0], crafts.recipe("smithing:long_sword:3")
    b.skills["smithing"] = 100
    give(p, r)
    assert "level 20" in crafts.outlook(p, b, r)["obstacle"]
    b.rise_to(20)
    assert crafts.outlook(p, b, r)["obstacle"] is None
    b.skills["smithing"] = 5
    assert "needs Blacksmithing" in crafts.outlook(p, b, r)["obstacle"]
    assert crafts.chance_of(50, 50) == 70 and crafts.chance_of(65, 50) == 100 and crafts.chance_of(29, 50) == 0


def test_hired_hands():
    r = crafts.recipe("smithing:long_sword:3")
    assert crafts.hire(r, 1)["obstacle"] and not crafts.hire(r, 2)["obstacle"]
    assert crafts.hire(crafts.recipe("enchanting:plus:1"), 2)["obstacle"] and not crafts.hire(crafts.recipe("enchanting:plus:5"), 3)["obstacle"]
    p = party()
    give(p, r)
    work = crafts.craft(p, p.members[0], r, random.Random(1), skill=50)       # sure, but plain
    assert work.ok and work.item.key == r.makes and not work.improved


def test_salvage():
    p, rng = party(12), random.Random(2)
    assert crafts.salvage_of(rpg.ITEM_BY_KEY["heal_potion"]) is None
    p.members[1].give("the_avenger")
    work = crafts.salvage(p, p.members[1], crafts.find_target(p, "the_avenger"), rng)
    assert work.item.key == "bright_dust" and work.count >= 2 and crafts.find_target(p, "the_avenger") is None
    with pytest.raises(ValueError, match="wearing"):
        crafts.salvage(p, p.members[0], crafts.Target(p.members[0], p.members[0].equipment["weapon"], "weapon"), rng)


def test_nothing_is_gained_by_making_and_melting():
    """Taking a made piece apart never gives back more of its main material than went in."""
    for r in crafts.RECIPES.values():
        if r.gear:
            _, key, n = crafts.salvage_of(r.item)
            assert key in dict(r.needs) and n + 1 <= max(2, dict(r.needs)[key] + 1), r.key


def test_the_skills_are_for_everybody_and_cost_no_points_by_themselves():
    for cls in ("fighter", "mage", "monk"):
        ch = rpg.create_character("X", "human", cls, seed=1)
        assert all(ch.may_learn(s) for s in rpg.CRAFT_SKILLS)
        start = {s: ch.skill(s) for s in rpg.CRAFT_SKILLS}
        ch.rise_to(8)
        assert {s: ch.skill(s) for s in rpg.CRAFT_SKILLS} == start
    assert rpg.create_character("X", "dwarf", "fighter", seed=1).skill("smithing") >= 15


# --------------------------------------------------------------------- loot
def test_loot_goes_beyond_the_catalogue_and_holds_materials():
    rng = random.Random(3)
    found = [random_item(45, rng)[0] for _ in range(600)]
    assert max(i.level for i in found) > 40 and all(i.key in rpg.ITEM_BY_KEY for i in found)
    assert all(random_item(12, rng)[0].level <= 18 for _ in range(300))
    wolves = [roll_loot(rpg.SAMPLE_MONSTERS["wolf"].spawn_group(rng, 4), rng) for _ in range(40)]
    assert any(it.key == "hide" for d in wolves for it, _ in d.items)
    assert any(it.kind == "material" for it, _ in treasure_chest(30, rng).items)


def test_a_rune_of_power_strengthens_spells():
    from worldgen.rpg import cast_outside_combat
    p = party(12)
    healer = rpg.create_character("Al", "human", "priest", seed=2)
    healer.rise_to(12)
    p.members.append(healer)
    spell = rpg.SPELL_BY_KEY["heal_wounds"]

    def healed():
        b = p.members[0]
        b.max_hp, b.hp, healer.sp = 999, 1, {k: [99, 99] for k in healer.sp}
        cast_outside_combat(healer, spell, 5, b, rng=random.Random(5))
        return b.hp - 1
    plain = healed()
    healer.equipment["head"] = forge.make("steel_helm", rune="power", rank=3)
    assert healer.worn_mod("spell_power") == 18 and healed() > plain > 0
    healer.equipment["legs"] = forge.make("leather_leggings", rune="power", rank=2)
    healer.equipment["feet"] = forge.make("leather_boots", rune="might", rank=1)
    assert healer.worn_mod("spell_power") == 18 and healer.worn_mod("str") == 1      # the same rune twice: the stronger one


def test_enchanting_and_taking_apart_gains_nothing():
    for r in crafts.recipes("enchanting"):
        base = rpg.ITEM_BY_KEY["long_sword" if r.change[0] == "plus" or "weapon" in forge.RUNE_BY_KEY[r.change[1]].on else "steel_helm"]
        made = crafts.changed(r, base)
        skill, key, n = crafts.salvage_of(made)
        spent = sum(k * rpg.ITEM_BY_KEY[i].value for i, k in r.needs)
        if made.magical:                                                      # a rune of the Edge leaves plain steel
            assert skill == "enchanting" and (n + 1) * rpg.ITEM_BY_KEY[key].value <= spent, r.key


def test_armour_beyond_fifty_counts_half():
    class Wall:
        higher_dao = None

        def __init__(self, ac):
            self.ac = ac

        def armor_class(self):
            return self.ac
    assert [rpg.Encounter._armour(Wall(0), Wall(10 - v)) for v in (40, 50, 70)] == [40, 50, 60]


# -------------------------------------------------------------------- shops
def test_materials_are_traded():
    for m in MATERIALS:
        it = rpg.ITEM_BY_KEY[m.key]
        assert it.stackable and is_staple(it) and shop_kind_of(it) == m.trade
    assert rpg.ITEM_BY_KEY["star_iron_ore"].level > MAX_ITEM_LEVEL[3]         # the best is not for sale


def test_self_made_goods_sell_for_their_materials(world):
    from worldgen.play.shops import Shop
    p, rng = party(12), random.Random(1)
    b = p.members[0]
    b.skills["smithing"] = b.skills["leatherworking"] = 60
    r = crafts.recipe("smithing:blunderbuss:1")
    give(p, r, 4)
    shop = Shop("t:general", "general", "Goods", 3)
    shop.gold = 10 ** 6
    work = crafts.craft(p, b, r, rng)
    maker = work.owner
    row = next(x for x in shop.buying(maker, p) if x["key"] == work.item.key)
    assert row["made"] and row["offer"] <= crafts.material_value(r) * 0.45 < shop.offer(work.item, maker) / 5
    maker.give(work.item)                                                     # the same piece again, but found
    two = shop.offer(work.item, maker, 2, p)
    assert row["offer"] + shop.offer(work.item, maker) - 1 <= two <= row["offer"] + shop.offer(work.item, maker) + 1
    assert shop.sell(p, maker, work.item.key).gold == row["offer"]            # the self-made one goes first
    assert shop.sell(p, maker, work.item.key).gold == shop.offer(work.item, maker) and not p.made
    # an enchanted find is worth what it was plus the dust
    maker.give("bastard_sword")
    plus = crafts.recipe("enchanting:plus:1")
    give(p, plus)
    work = crafts.craft(p, b, plus, rng, crafts.find_target(p, "bastard_sword"), skill=85)
    worth = rpg.ITEM_BY_KEY["bastard_sword"].value + crafts.material_value(plus)
    assert shop.offer(work.item, None, 1, p) == int(min(worth, work.item.value) * 0.4)
    # arrows: what was shot is forgotten
    arrows = crafts.recipe("leatherworking:arrow")
    give(p, arrows)
    crafts.craft(p, b, arrows, rng, skill=85)
    assert len(p.made_worth("arrow")) == arrows.count
    for m in p.members:
        m.take("arrow", m.count("arrow")) if m.count("arrow") else None
    assert p.made_worth("arrow") == []
    p.prune_made({"arrow": 3})                                                # three lie on the ground
    assert len(p.made["arrow"]) == 3
    p.prune_made()
    assert "arrow" not in p.made


# ---------------------------------------------------------------- gathering
def test_mining_takes_what_the_ground_holds(world):
    p, clock = party(6), GameClock()
    p.members[0].skills["mining"] = 40
    cfg, mined = world.config, set()
    tx, ty = world.starts[0]
    n = cfg.region_tiles_per_world_tile * cfg.chunk_size
    spot = None
    for k in range(6):
        x, y = tx * n + 100 + 90 * k, ty * n + 200
        near = gather.seams(world, x, y, 30, 6)
        if near:
            spot = (x + near[0].dx, y + near[0].dy, near[0])
            break
    assert spot is not None
    x, y, seam = spot
    c = world.chunk(x // cfg.chunk_size, y // cfg.chunk_size)
    assert M.mid(seam.mineral) in c.materials[x % cfg.chunk_size // 6 * 6:, y % cfg.chunk_size // 6 * 6:]
    seen = 0
    while gather.seams(world, x, y, gather.reach(p), 0, mined):
        take = gather.mine(p, world, x, y, mined, clock)
        if not take.used:
            break                                                             # beyond this miner
        assert take.minutes >= gather.DIG_MINUTES
        mined.update(take.used)
        seen += 1
    assert seen >= 1 and "no ore" in gather.mine(p, world, x, y, {q.id for q in gather.seams(world, x, y, 99)}, clock).text


def test_found_in_names_what_a_tile_yields(world):
    rows = gather.found_in(world, *world.starts[0])
    assert rows and abs(sum(share for _, share, _ in rows) - 1) < 1e-9
    assert all(k in rpg.ITEM_BY_KEY and 0 <= skill <= 100 for k, _, skill in rows) and rows == gather.found_in(world, *world.starts[0])


def test_picking_herbs():
    p, clock = party(), GameClock()
    plants = [(10, 10, "valley_herb"), (11, 10, "valley_herb"), (12, 10, "hemp")]
    p.members[1].skills["herbalism"] = 25
    take = gather.pick(p, plants, 2, 7, clock)
    assert take.used == [(10, 10), (11, 10)] and take.minutes == 10
    assert crafts.held(p, "healing_herb") == sum(n for _, n, _ in take.items)
    assert gather.fell(p, (3, 3), "oak", 7, clock).items[0][0].key == "wood"


def test_dungeon_nodes(world):
    from worldgen.dungeon import Delve, dungeon_sites
    site = dungeon_sites(world)[0]
    clock = GameClock()
    p = party(12)
    for m in p.members:
        m.skills["mining"] = m.skills["herbalism"] = 60
    d = Delve(world.dungeon(site.id), p, clock=clock)
    here = d.nodes
    assert here and here == Delve(world.dungeon(site.id), p, clock=clock).nodes
    at, node = next(iter(here.items()))
    assert d.floor.tile(*at) == "." and at not in d.floor.chests and at not in d.floor.traps
    assert "harvest" not in d.actions()
    d.pos = at
    d.here.seen.add(at)
    assert "harvest" in d.actions() and any(f["kind"] == "node" for f in d.view()["features"]) and d.text()
    had = crafts.held(p, node.material)
    d.do("harvest")
    assert crafts.held(p, node.material) > had and "harvest" not in d.actions()
    again = Delve(world.dungeon(site.id), p, clock=clock).load(json.loads(json.dumps(d.to_dict())))
    assert at not in again.nodes
    clock.advance(gather.NODE_DAYS * 24 * 60)
    assert at in again.nodes


def test_gathering_below_with_full_packs_leaves_the_rest_on_the_ground(world):
    from worldgen.dungeon import Delve, dungeon_sites
    site = dungeon_sites(world)[0]
    p = party(12)
    for m in p.members:
        m.skills["mining"] = m.skills["herbalism"] = 60
        m.give("short_sword", 40)
    d = Delve(world.dungeon(site.id), p, clock=GameClock())
    d.pos, node = next(iter(d.nodes.items()))
    d.here.seen.add(d.pos)
    note, = d.do("harvest")
    assert note.data["items"] and all(who is None for _, _, who in note.data["items"])
    assert sum(m.left.get(node.material, 0) for m in p.members) == sum(n for _, n, _ in note.data["items"])


# ------------------------------------------------------------------- screen
def test_crafting_in_the_game(world):
    pygame = pytest.importorskip("pygame")
    os.environ["SDL_VIDEODRIVER"] = "dummy"
    from gameui import save
    from gameui.app import App
    from gameui.game import Game
    from gameui.workshop import TABS

    game = Game(world)
    me = game.rpg.members[0]
    give(game.rpg, crafts.recipe("smithing:short_sword:1"), 5)
    game.rpg.members[1].give("arcane_dust", 9)
    game.refresh()
    row = next(i for i in game.party[0].inventory if i.kind == "material")
    assert row.qty >= 5 and "Iron Ore" in row.description
    app = App(game, (1280, 800))
    try:
        def key(k):
            app.handle(pygame.event.Event(pygame.KEYDOWN, key=k, mod=0, unicode=""))
        key(pygame.K_h)
        shop = game.workshop
        assert shop is not None and game.busy and not game.move(1, 0)
        for craft, _ in TABS:
            shop.open(craft)
            app.draw()
            key(pygame.K_DOWN)
            app.draw()
        shop.open("smithing")
        shop.pick(next(i for i, r in enumerate(shop.rows()) if r.key == "smithing:short_sword:1"))
        before, lines = game.minutes, len(game.log)
        key(pygame.K_RETURN)
        if game.town_in_reach:                                                   # it can be done, so the bench asks for whom
            assert app.dialog.title == "Who is it for?" and game.minutes == before
            key(pygame.K_RETURN)
        assert len(game.log) > lines and (game.minutes > before) == game.town_in_reach
        key(pygame.K_ESCAPE)
        assert game.workshop is None
        game.mined.add((1, 2, "hematite"))
        made = forge.make(rpg.ITEM_BY_KEY["long_sword"], 3, quality=1, plus=2)
        me.give(made)
        again = save.restore(json.loads(json.dumps(save.to_dict(game), default=lambda v: v.item())), world)
        assert again.rpg.made == game.rpg.made
        assert again.mined == game.mined and made in again.rpg.members[0].inventory
        old = save.to_dict(game)
        del old["mined"], old["made"]                                                      # a save from before the mines
        assert save.restore(old, world).mined == set()
    finally:
        pygame.quit()


def test_dropping_a_self_made_piece_does_not_make_it_a_find(world):
    from gameui.game import Game
    game = Game(world)
    p, r = game.rpg, crafts.recipe("smithing:short_sword:1")
    give(p, r)
    work = crafts.craft(p, p.members[0], r, random.Random(1), skill=50)
    owner = next(m for m in p.members if work.item in m.inventory)
    owner.inventory.remove(work.item)
    game.piles.lay(game.spot, work.item.key)
    p.prune_made(game.piles.counts())
    assert p.made_worth(work.item.key) == []                                  # not at hand
    game.piles.take(p, game.spot)
    assert p.made_worth(work.item.key) == [crafts.material_value(r)]


def test_taking_apart_with_full_packs(world, monkeypatch):
    p = party(12)
    p.members[1].give("the_avenger")
    for m in p.members:
        monkeypatch.setattr(type(m), "room_for", lambda self, it: 0)
    work = crafts.salvage(p, p.members[1], crafts.find_target(p, "the_avenger"), random.Random(2))
    assert work.ok and p.members[0].left["bright_dust"] == work.count
