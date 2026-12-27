"""Writes the array stones and some journeys of a world of the Python game, for ``roads_compare.gd``:

    python godot/tests/roads_reference.py OUT.json SEED SIZE
"""
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from worldgen import WorldConfig, generate_world  # noqa: E402
from worldgen.play.clock import GameClock  # noqa: E402
from worldgen.play.travel import TravelError, plan_route  # noqa: E402
from worldgen.play.waystones import Waystones  # noqa: E402

out, seed, size = Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
world = generate_world(WorldConfig.preset(size, seed=seed))
w, h = world.config.width, world.config.height
clock = GameClock(600)
stones = Waystones(world, clock)
dice = random.Random(seed)
have = [[x, y] for y in range(h) for x in range(w) if stones.has_stone(x, y)]
some = dice.sample(have, min(50, len(have)))
raised = []
for t in some:
    s = stones.in_tile(*t)
    raised.append([t, s and [s.id, s.name, list(s.position)]])
all_ = [s for s in (stones.in_tile(*t) for t in have) if s]
for s in dice.sample(all_, min(12, len(all_))):
    stones.touch(s)
told = [[s.id, [[r["id"], r["toll"], bool(r["known"])] for r in stones.destinations(s)]] for s in all_ if stones.told(s)][:30]
dry = [(x, y) for y in range(h) for x in range(w) if not world.fields["ocean"][y, x]]
ways = []
for _ in range(60):
    a, b, level, minutes = dice.choice(dry), dice.choice(dry), dice.choice((1, 3, 6, 12, 25)), dice.randint(0, 5000)
    try:
        r = plan_route(world, a, b, level=level)
        ways.append([a, b, level, minutes, round(r.hours, 6), r.nights_from(GameClock(minutes)), [list(t) for t in r.path]])
    except TravelError as e:
        ways.append([a, b, level, minutes, str(e)])
out.write_text(json.dumps({"seed": seed, "side": w, "have": have, "raised": raised, "touched": list(stones.touched), "told": told, "ways": ways}))
print(len(have), "stones", len(told), "cities", len(ways), "ways")
