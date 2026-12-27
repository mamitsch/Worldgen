"""Writes what the quest boards of a world of the Python game offer to some parties, for ``quest_compare.gd``:

    python godot/tests/quest_reference.py OUT.json SEED SIZE
"""
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from worldgen import WorldConfig, generate_world, rpg  # noqa: E402
from gameui.party import default_party  # noqa: E402
from worldgen.dungeon.book import DungeonBook  # noqa: E402
from worldgen.play.clock import GameClock  # noqa: E402
from worldgen.play.reputation import halls  # noqa: E402
from worldgen.play.services import settlement_tier  # noqa: E402
from worldgen.quests import QuestBook  # noqa: E402
from worldgen.rpg import items  # noqa: E402

out, seed, size = Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3]


def plain(q, book, party) -> dict:
    return {"id": q.id, "kind": q.kind, "giver": q.giver, "payer": q.payer, "title": q.title, "text": q.text, "level": q.level, "gold": q.gold, "xp": q.xp,
            "item": list(q.item or ()), "tile": list(q.tile), "person": q.person, "species": q.species, "name": q.name, "look": q.look, "goods": q.goods,
            "foe_level": q.foe_level, "guards": q.guards, "count": q.count, "dungeon": -1 if q.dungeon is None else q.dungeon, "depth": q.depth,
            "room": q.room if q.kind in ("relic", "rescue") else -1, "days": q.days or 0, "reward": book.reward(q, party)}


world = generate_world(WorldConfig.preset(size, seed=seed))
dice = random.Random(seed)
sites = [s for s in world.sites if settlement_tier(s) and s.ruined is None]
runs = []
for i, site in enumerate(dice.sample(sites, min(14, len(sites)))):
    level = dice.choice((1, 1, 2, 4, 7, 12, 20))
    party = default_party(seed)
    for m in party.members:
        m.rise_to(level)
    clock = GameClock(dice.randint(480, 40 * 1440))
    book = QuestBook(world, DungeonBook(world), clock)
    rows = [plain(q, book, party) for q in book.board(site, party)]
    calls = [plain(q, book, party) for q in book.people(site, party)]
    work = {f: [plain(q, book, party) for q in book.work(site, f, party)] for f in halls(world).get(site.id, ())}
    dens = []
    for q in book.board(site, party)[:] + book.people(site, party)[:]:
        if q.kind in ("hunt", "stray"):
            book.take(q.id)
            dens.append([q.id, *book.den_of(q)])
    paid = []
    for q in list(book.open):
        book.beaten(q)
        paid.append([q.id, book.claim(q.id, q.payer, party), [m.xp for m in party.members], [m.gold for m in party.members]])
    near = dice.choice(sites)
    more = [plain(q, book, party) for q in book.board(near, party)]
    runs.append({"site": site.id, "level": level, "minutes": int(clock.minutes), "board": rows, "people": calls, "work": work, "dens": dens, "paid": paid, "near": near.id, "more": more})
out.write_text(json.dumps({"seed": seed, "side": world.config.width, "runs": runs}))
print(len(runs), "places")
