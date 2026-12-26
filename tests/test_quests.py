"""Quest boards: what they offer, how quests are done and paid, and that a save keeps them."""
import json
import os

import pytest

from worldgen import WorldConfig, generate_world
from worldgen.data import fauna
from worldgen.play import ShopError, gather, settlement_tier
from worldgen.quests import BOARD_KINDS, CLEAR, CULL, FETCH, HUNT, LETTER, ORE, PEOPLE_KINDS, PLANTS, QUEST_RULES, RELIC, RESCUE, STRAY
from gameui import combat, save
from gameui.game import Game

DAY = 24 * 60


@pytest.fixture(scope="module")
def world():
    return generate_world(WorldConfig.preset("pocket", seed=7))


@pytest.fixture()
def game(world):
    return Game(world)


@pytest.fixture(autouse=True)
def saves(tmp_path, monkeypatch):
    monkeypatch.setenv("WORLDGEN_SAVES", str(tmp_path / "saves"))


def _home(game):
    return game.world.sites[game.town_here().settlement]


def _take(game, kind):
    """The first quest of a kind that some board of the world offers in some week."""
    q = game.quests
    for _ in range(6):
        for site in game.world.sites:
            if settlement_tier(site):
                for n in q.board(site, game.rpg) + q.people(site, game.rpg):
                    if n.kind == kind:
                        return q.take(n.id)
        game.clock.minutes += 7 * DAY
    raise AssertionError(f"no board offers {kind}")


def _win(game):
    """Fight the open battle to the end with a party that cannot lose."""
    for m in game.rpg.members:
        m.max_hp = m.hp = 5000
    game.battle.enc.run()
    game.battle_events([])
    assert game.battle.state == combat.WON
    game.end_battle()


def test_boards_offer_work_that_exists_and_can_be_reached(world, game):
    quiet = []
    for site in world.sites:
        tier = settlement_tier(site)
        assert game.quests.has_board(site) == (tier > 0)
        if not tier:
            continue
        notices = game.quests.board(site, game.rpg)
        assert 0 < len(notices) <= QUEST_RULES.notices[tier]
        quiet.append(notices[0].kind not in (HUNT, CULL))
        assert game.quests.board(site, game.rpg) is notices          # the same all week
        for q in notices:
            x, y = q.tile
            assert not world.fields["ocean"][y, x] and q.gold > 0 and q.xp > 0 and q.count > 0 and not q.done
            if q.kind == HUNT:
                assert not fauna.BY_KEY[q.species].benign and q.name in q.title
            if q.kind == LETTER:
                assert q.payer != site.id and game.quests.has_board(q.payer)
            if q.kind == CLEAR:
                assert world.sites[q.dungeon] and q.level == game.dungeons.dungeon(world.sites[q.dungeon]).recommended(q.depth)
    assert sum(quiet) <= 0.1 * len(quiet)                            # something to fight comes first, unless the land around has nothing


def test_every_kind_of_notice_goes_up_sooner_or_later(world, game):
    kinds = set()
    for _ in range(6):
        for site in world.sites:
            kinds |= {q.kind for q in game.quests.board(site, game.rpg)}
        game.clock.minutes += 7 * DAY
    assert kinds == set(BOARD_KINDS)


def test_no_two_boards_send_the_party_to_the_same_target(world, game):
    notices = [q for s in world.sites if settlement_tier(s) for q in game.quests.board(s, game.rpg)]
    dens = [q.tile for q in notices if q.kind in (HUNT, CULL)]
    dungeons = [q.dungeon for q in notices if q.kind == CLEAR]
    assert len(set(dens)) == len(dens) and len(set(dungeons)) == len(dungeons)


def test_new_notices_go_up_every_week_and_taken_quests_stay(game):
    home, q = _home(game), game.quests
    before = [n.title for n in q.board(home, game.rpg)]
    taken = q.take(q.board(home, game.rpg)[0].id)
    assert taken not in q.board(home, game.rpg) and q.open == [taken]
    with pytest.raises(ShopError):
        q.take(taken.id)
    taken.deadline = None
    game.clock.minutes += 7 * DAY
    assert [n.title for n in q.board(home, game.rpg)] != before and q.open == [taken]
    q.drop(taken.id)
    assert not q.open


def test_a_party_can_only_carry_so_many(game):
    q, sites = game.quests, [s for s in game.world.sites if settlement_tier(s)]
    ids = [n.id for s in sites for n in q.board(s, game.rpg) if n.kind != LETTER]
    for i in ids[:QUEST_RULES.max_open]:
        q.take(i)
    with pytest.raises(ShopError):
        q.take(ids[QUEST_RULES.max_open])
    q.give("defend", sites[0], title="Hold the wall", text="", level=5)       # what is not from a board always fits
    assert len(q.open) == QUEST_RULES.max_open + 1


def test_a_hunt_ends_at_the_den_and_is_paid_at_the_board(game):
    q = _take(game, HUNT)
    game.place_in_tile(*q.tile)
    game.crossed()
    assert any(q.name in line for line in game.log)                  # its tracks are found
    x, y = game.quests.den_of(q)
    assert game.walkable(x, y) and 0 < game.quests.gap(q, game.x, game.y)[0]
    step = next(d for d in ((1, 0), (-1, 0), (0, 1), (0, -1)) if game.walkable(x + d[0], y + d[1]) and game.creature_at(x, y) is None)
    game.x, game.y, game.grace = x + step[0], y + step[1], 0
    game.crossed()
    game.move(-step[0], -step[1])
    assert game.battle is not None and game.battle.quest is q and not game.battle.indoors
    assert any(g.given == q.name for g in game.battle.groups)
    _win(game)
    assert q.done and game.quests.near(x, y) is None
    payer = game.world.sites[q.payer]
    with pytest.raises(ShopError):
        game.quests.claim(q.id, next(s for s in game.world.sites if s.id != payer.id), game.rpg)
    gold, xp = game.party_gold(), [m.xp for m in game.rpg.members]
    game.town = game.book.at(payer)
    game.claim_quest(q.id)
    assert game.party_gold() == gold + q.gold and all(m.xp > b for m, b in zip(game.rpg.members, xp))
    assert not game.quests.open and game.quests.finished == 1


def test_only_monsters_in_the_named_land_count(game):
    q = _take(game, CULL)

    class Fallen:
        def __init__(self, key):
            self.template = type("T", (), {"key": key})
    beast = Fallen(next(s.key for s in fauna.BY_KEY.values() if s.benign))
    monster = Fallen(next(s.key for s in fauna.BY_KEY.values() if not s.benign))
    far = ((q.tile[0] + 5) % game.cfg.width, q.tile[1])
    assert not game.quests.slain(far, [monster]) and not game.quests.slain(q.tile, [beast])
    assert game.quests.slain(q.tile, [monster, beast, monster]) == [q] and q.progress == 2
    game.quests.slain(((q.tile[0] + 1) % game.cfg.width, q.tile[1]), [monster] * 99)
    assert q.done and q.progress == q.count


def test_a_dungeon_quest_is_done_with_its_boss(game):
    q = _take(game, CLEAR)
    site = game.world.sites[q.dungeon]
    game.x, game.y = game.dungeons.entrance(site)
    game.enter_dungeon()
    game.delve.passages[game.delve._who] = q.depth - 1
    game.delve_notes([])
    assert not q.done
    game.delve.passages[game.delve._who] = q.depth
    game.delve_notes([])
    assert q.done and "done" in game.log[-1]


def test_a_letter_is_paid_where_it_goes(game):
    q = _take(game, LETTER)
    assert not game.quests.due(q.giver, game.rpg) and game.quests.due(q.payer, game.rpg) == [q]
    game.town = game.book.at(q.payer)
    game.claim_quest(q.id)
    assert not game.quests.open


def test_goods_are_counted_kept_from_the_shop_and_handed_over(game):
    q, (a, b) = _take(game, FETCH), game.rpg.members[:2]
    payer = game.world.sites[q.payer]
    a.give(q.goods, q.count - 1)
    assert not game.quests.due(payer, game.rpg)
    b.give(q.goods, 3)
    assert game.quests.due(payer, game.rpg) == [q] and str(q.count) in game.quest_state(q)
    shop = next(sh for sh in game.town_here().shops if sh.kind == "general")
    shop.gold = 10 ** 6
    shop.sell_trophies(game.rpg, game.quests.wanted())
    assert game.quests.carried(q, game.rpg) == q.count                 # only what is left over was sold
    a.give(q.goods, 1)
    game.quests.claim(q.id, payer, game.rpg)
    assert sum(m.count(q.goods) for m in game.rpg.members) == 1


@pytest.mark.parametrize("kind", [ORE, PLANTS])
def test_ore_and_plants_are_there_and_only_what_the_party_gathers_counts(game, kind, monkeypatch):
    q, payer, first = _take(game, kind), None, game.rpg.members[0]
    q.deadline, payer = None, game.world.sites[q.payer]
    first.give(q.goods, q.count)                                       # bought in a shop
    assert not game.quests.due(payer, game.rpg) and "0 of" in game.quest_state(q)
    first.take(q.goods, q.count)
    game.place_in_tile(*q.tile)
    game.crossed()
    assert "Search (F)" in game.quest_state(q)
    monkeypatch.setattr(game, "pass_time", lambda *_a, **_k: None)     # nothing disturbs the work
    n, size = game.cfg.region_tiles_per_world_tile, game.cfg.chunk_size
    for k in range(n * n):
        if game.quests.ready(q, game.rpg):
            break
        c = game.world.chunk(q.tile[0] * n + k % n, q.tile[1] * n + k // n)
        spots = [(s.dx, s.dy) for s in gather.seams(game.world, c.origin[0] + size // 2, c.origin[1] + size // 2, gather.reach(game.rpg), 4)
                 if gather.ORE_OF[s.mineral][0] == q.goods] if kind == ORE else \
            [(p.x - c.origin[0] - size // 2, p.y - c.origin[1] - size // 2) for p in c.plants if p.layer == 0 and gather.material_of(p.species) == q.goods]
        for dx, dy in spots[:8]:
            game.x, game.y = c.origin[0] + size // 2 + dx, c.origin[1] + size // 2 + dy
            game.clock.minutes += 1
            game.dig() if kind == ORE else game.gather()
    assert game.quests.due(payer, game.rpg) == [q]
    had = sum(m.count(q.goods) for m in game.rpg.members)
    game.quests.claim(q.id, payer, game.rpg)
    assert sum(m.count(q.goods) for m in game.rpg.members) == had - q.count


def test_a_piece_counts_for_one_quest_only(game):
    a = _take(game, ORE)
    b = game.quests.give(ORE, a.giver, title="More", text="", level=1)
    b.goods, b.count = a.goods, 5
    game.quests.gathered([("wood", 9), (a.goods, a.count + 2)])
    assert (a.progress, b.progress) == (a.count, 2)


def _down(game, q):
    site = game.world.sites[q.dungeon]
    game.x, game.y = game.dungeons.entrance(site)
    game.enter_dungeon()
    return game.delve


@pytest.mark.parametrize("by_boss", [False, True])
def test_a_relic_lies_in_its_chest_or_in_the_hoard(game, by_boss):
    q = _take(game, RELIC)
    d = _down(game, q)
    assert any(c.id == q.room for c in d.dungeon.floor(q.depth).chests.values()) and not q.done
    if by_boss:
        d.passages[d._who] = (q.depth + 2) // 3 * 3
    else:
        d.state[q.depth].opened.add(q.room)
    game.delve_notes([])
    assert q.done


def test_a_lost_party_is_found_and_led_out(game):
    q = _take(game, RESCUE)
    assert q.person and q not in game.quests.board(q.giver, game.rpg)
    d = _down(game, q)
    d.enter(q.depth)
    game.delve_notes([])
    assert q.progress == 0
    d.pos = d.floor.rooms[q.room].center
    game.delve_notes([])
    assert q.progress == 1 and not q.done and q.name in game.log[-1]
    back = json.loads(json.dumps(game.quests.to_dict()))
    assert back["open"][0]["progress"] == 1
    d.over = "left"
    game.delve_notes([])
    assert q.done and game.delve is None and q.person.split(",")[0] in " ".join(game.log[-3:])


@pytest.mark.parametrize("cornered", [False, True])
def test_a_stray_is_found_and_freed(game, cornered):
    q = _take(game, STRAY)
    q.species, q.guards = ("wolf", 2) if cornered else ("", 0)
    game.place_in_tile(*q.tile)
    game.meet(q)
    assert (game.battle is not None) == cornered and q.done != cornered
    if cornered:
        assert not any(g.given for g in game.battle.groups)
        _win(game)
    assert q.done and not game.quests.dens(q.tile)


def test_people_ask_for_what_no_board_prints(world, game):
    asked = []
    for week in range(4):
        for s in world.sites:
            found = game.quests.people(s, game.rpg)
            assert not found or settlement_tier(s)
            assert game.quests.people(s, game.rpg) is found
            asked += found
        game.clock.minutes += 7 * DAY
    assert {q.kind for q in asked} == set(PEOPLE_KINDS) and all(q.person and q.payer == q.giver for q in asked)


def test_an_urgent_quest_is_lost_when_its_days_are_over_and_others_wait(game):
    home, heard = _home(game), []
    game.quests.subscribe(lambda q, what: heard.append((q.id, what)))
    slow = game.quests.give("errand", home, title="No hurry", text="", level=1)
    late = game.quests.give("errand", home, title="Hurry", text="", level=1, days=2)
    kept = game.quests.give("errand", home, title="In time", text="", level=1, days=2, count=2)
    game.pass_time(DAY)
    assert game.quests.hours_left(late) == 24 and game.quests.hours_left(slow) is None
    game.quests.advance(kept, 2)
    game.pass_time(2 * DAY)
    assert game.quests.open == [slow, kept] and (late.id, "failed") in heard and (kept.id, "done") in heard
    assert "too late" in " ".join(game.log)


def test_quests_that_come_from_no_board(game):
    home, heard = _home(game), []
    game.quests.subscribe(lambda q, what: heard.append(what))
    deadline = game.minutes + 3 * DAY
    q = game.quests.give("defend", home, id="defend:1:1", title="Hold the wall", text="They come at night.", level=3,
                         gold=60, xp=600, deadline=deadline, can_drop=False, data={"wave": 2})
    with pytest.raises(ValueError):
        game.quests.give("defend", home, id="defend:1:1", title="", text="", level=3)
    assert game.quests.drop(q.id) is None and game.quests.get("defend:1:1") is q
    book = json.loads(json.dumps(game.quests.to_dict()))
    game.quests.load(book)
    q = game.quests.get("defend:1:1")
    assert q.data == {"wave": 2} and q.deadline == deadline and not q.can_drop
    game.rpg.members[0].hp = 0
    game.rpg.members[0].conditions["dead"] = None
    living = [m for m in game.rpg.members if m.alive]
    gold, xp = game.party_gold(), [m.xp for m in living]
    game.quests.finish(q.id, game.rpg)
    assert game.party_gold() == gold + 60 and [m.xp - b for m, b in zip(living, xp)] == [600 // len(living)] * len(living)
    game.quests.give("defend", home, id="defend:1:2", title="Again", text="", level=3)
    game.quests.fail("defend:1:2")
    assert heard == ["taken", "done", "paid", "taken", "failed"] and not game.quests.open


def test_one_quest_never_pays_more_than_part_of_a_level(game):
    home, party = _home(game), game.rpg
    def way(m):
        return m.cls.xp_for_level(m.level + 1) - m.cls.xp_for_level(m.level)
    q = game.quests.give("defend", home, title="Far above them", text="", level=9, xp=500_000)
    shares = game.quests.shares(q, party)
    assert all(shares[m.uid] == int(QUEST_RULES.level_share * way(m)) for m in party.members)
    assert f"{round(sum(shares.values()) / len(shares))} experience each" in game.quests.reward(q, party)
    before = {m.uid: m.xp for m in party.members}
    game.quests.finish(q.id, party)
    assert {m.uid: m.xp - before[m.uid] for m in party.members} == shares
    for m in party.members:                                  # at the end of the ladder nothing breaks
        m.level = q.level = m.rules.max_level
    assert all(x > 0 for x in game.quests.shares(q, party).values())


def test_a_save_keeps_boards_and_quests(game, world):
    home = _home(game)
    hunt = _take(game, HUNT)
    game.quests.den_of(hunt)
    cull = _take(game, CULL)
    cull.progress = 1
    game.quests.board(home, game.rpg)
    game.quests.people(home, game.rpg)
    back = save.load(save.save(game), world)
    assert back.quests.to_dict() == game.quests.to_dict()
    assert back.quests.open == game.quests.open
    assert back.quests.board(home, back.rpg) == game.quests.board(home, game.rpg)
    assert back.quests._next == game.quests._next
    back.quests.beaten(back.quests.get(hunt.id))                     # and the game hears of it as before
    assert hunt.name in back.log[-1] and not hunt.done


def test_a_save_from_before_the_quests_loads(game, world):
    data = save.to_dict(game)
    del data["quests"]
    back = save.restore(json.loads(json.dumps(data, default=lambda v: v.item())), world)
    assert not back.quests.open and back.quests.board(_home(back), back.rpg)


@pytest.mark.parametrize("size", [(1280, 800), (960, 600)])
def test_the_board_and_the_quest_log_draw_and_take_clicks(game, size):
    pygame = pytest.importorskip("pygame")
    os.environ["SDL_VIDEODRIVER"] = "dummy"
    from gameui.app import TABS, App

    app = App(game, size)
    try:
        app.tab = TABS.index("Quests")
        app.draw()
        game.open_town()
        app.open_service("quests")
        app.draw()
        first = game.notices()[0]
        row = next(r for r, run in app.hits if getattr(run, "__defaults__", None) and first in run.__defaults__)
        app.click(row.center)
        assert game.quests.open == [first]
        app.draw()                                       # it is in the log now, with a button to drop it
        app.ask_drop(first)
        app.draw()
        app.dialog_key(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_k, mod=0))
        assert game.quests.open == [first]
        app.open_service("people")
        app.draw()
        app.open_service("quests")
        first.payer = game.town.settlement
        game.quests.advance(first, first.count)
        app.draw()
        row = next(r for r, run in app.hits if getattr(run, "__defaults__", None) and first in run.__defaults__)
        app.click(row.center)
        assert not game.quests.open
        game.leave_town()
        hunt = _take(game, HUNT)
        for kind in (FETCH, RELIC, RESCUE, STRAY):
            _take(game, kind)
        for n in range(6):
            app.quest_scroll = n
            app.draw()
        game.toggle_map()
        app.draw()
        game.toggle_map()
        game.place_in_tile(*hunt.tile)
        game.crossed()
        app.draw()
    finally:
        pygame.quit()
