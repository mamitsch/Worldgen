"""Writes what happens at the strongholds of the Python game over some months, and the waves of its sieges, for ``keeps_compare.gd``:

    python godot/tests/keeps_reference.py OUT.json SEED SIZE
"""
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from gameui.party import default_party  # noqa: E402
from worldgen import WorldConfig, generate_world  # noqa: E402
from worldgen.dungeon.book import DungeonBook  # noqa: E402
from worldgen.play.clock import GameClock  # noqa: E402
from worldgen.play.guards import Guards  # noqa: E402
from worldgen.play.reputation import Reputation  # noqa: E402
from worldgen.play.strongholds import Strongholds  # noqa: E402
from worldgen.quests import QuestBook  # noqa: E402

out, seed, size = Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
world = generate_world(WorldConfig.preset(size, seed=seed))
dice = random.Random(seed)
party = default_party(seed)
clock = GameClock(600)
quests = QuestBook(world, DungeonBook(world), clock)
keeps = Strongholds(world, clock, quests)
guards = Guards(world, clock, keeps)
rep = Reputation(world, clock, guards, lambda: party.members)
some = list(keeps.sites.values())[:4]
steps = []
for i in range(420):
    clock.advance(dice.choice((0, 20, 60, 400, 1500, 4000)))
    s = dice.choice(some)
    what = dice.choice(("go", "away", "used", "used", "land", "land", "boss", "siege", "siege", "siege", "blame"))
    fighting = [k for k in some if keeps.can_fight(k.id)]
    if fighting and dice.random() < 0.6:
        s, what = dice.choice(fighting), "siege"
    step = {"what": what, "site": s.id, "minutes": int(clock.minutes)}
    keeps.tick()
    if what == "go":
        keeps.arrive((s.x, s.y))
    elif what == "away":
        keeps.arrive((s.x, (s.y + 20) % world.config.height))
    elif what == "used":
        if keeps.refusal(s.id) is None:
            keeps.used(s.id)
    elif what in ("land", "boss"):
        keeps.beaten((s.x, s.y), what)
    elif what == "blame":
        guards.change(s.id, -6)
    elif what == "siege" and keeps.can_fight(s.id):
        fight = keeps.wave(s.id, party, dark=False)
        step["wave"] = [[m.name, m.level, m.max_hp, getattr(m.template, "aspect", "") or ""] for g in fight.monsters.groups for m in g]
        for m in party.members:
            m.hp = 1
        clock.advance(12)
        keeps.tick()
        step["won"] = dice.random() < 0.75
        keeps.after_wave(s.id, party, step["won"])
        step["hp"] = [m.hp for m in party.members]
    step["news"] = keeps.news()
    r = {k.id: keeps.report(k.id) for k in some}
    step["after"] = [[x["text"], x["duty"], x["refusal"] or "", x["standing"], x["beaten"], x["waves"], x["level"], x["top"], x["reward"], guards.ready(k)] for k, x in r.items()]
    step["quests"] = [[q.title, q.text, q.gold, q.level, int(q.deadline)] for q in quests.open]
    step["gold"] = sum(m.gold for m in party.members)
    rep.news()
    steps.append(step)
out.write_text(json.dumps({"seed": seed, "side": world.config.width, "some": [s.id for s in some], "steps": steps}))
print(len(steps), "steps,", sum("wave" in s for s in steps), "waves at", len(some), "strongholds")
