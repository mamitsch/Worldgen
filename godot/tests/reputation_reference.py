"""Writes halls, standings after many deeds, and fights of town guards of the Python game, for ``reputation_compare.gd``:

    python godot/tests/reputation_reference.py OUT.json SEED SIZE
"""
import json
import random
import sys
from pathlib import Path
from types import SimpleNamespace as NS

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from gameui.party import default_party  # noqa: E402
from worldgen import WorldConfig, generate_world  # noqa: E402
from worldgen.data import fauna  # noqa: E402
from worldgen.data.factions import FACTIONS  # noqa: E402
from worldgen.play.clock import GameClock  # noqa: E402
from worldgen.play.guards import Guards  # noqa: E402
from worldgen.play.reputation import Reputation, halls  # noqa: E402
from worldgen.play.services import settlement_tier  # noqa: E402
from worldgen.play.shops import ShopError  # noqa: E402

out, seed, size = Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
world = generate_world(WorldConfig.preset(size, seed=seed))
dice = random.Random(seed)
sites = [s for s in world.sites if settlement_tier(s) and s.kind != "stronghold"]
party = default_party(seed)
clock = GameClock(600)
guards = Guards(world, clock)
rep = Reputation(world, clock, guards, lambda: party.members)
keys = [f.key for f in FACTIONS]
kinds = [c for c in fauna.BY_KEY.values() if not getattr(c, "benign", False)]
some = dice.sample(sites, min(8, len(sites)))
steps = []
for i in range(240):
    clock.advance(dice.choice((0, 30, 600, 3000, 11000)))
    what = dice.choice(("faction", "faction", "faction", "town", "half", "failed", "join", "join", "leave", "wage", "guards", "level"))
    key, site = dice.choice(keys[:5] if i % 2 else keys), dice.choice(some)
    step = {"what": what, "faction": key, "site": site.id, "minutes": int(clock.minutes)}
    try:
        if what == "faction":
            n = dice.randint(1, 6)
            step["n"] = n
            for _ in range(n):
                rep.paid(NS(faction=key, giver=site.id, payer=site.id, data={}))
        elif what == "town":
            rep.paid(NS(faction="", giver=site.id, payer=site.id, data={}))
        elif what == "half":
            rep.paid(NS(faction="", giver=site.id, payer=site.id, data={"people": "half_elf"}))
        elif what == "failed":
            rep.lost(NS(faction=key))
        elif what == "join":
            rep.join(key)
        elif what == "leave" and i % 3 == 0:
            rep.leave(key)
        elif what == "wage":
            rep.take_wage(key)
        elif what == "level":
            step["level"] = dice.choice((3, 9, 17, 26))
            for m in party.members:
                m.rise_to(step["level"])
        elif what == "guards":
            level = guards.level(site.id) + dice.choice((-2, 0, 2, 5))
            c = dice.choice(kinds)
            pack = [NS(uid=k, species=c.key, level=max(1, level), aspect=dice.choice(("", "", "flame")) if k < 1 else "", hurt=dice.choice((0.0, 0.0, 0.4))) for k in range(dice.randint(1, 6))]
            step["pack"] = [[p.species, p.level, p.aspect, p.hurt] for p in pack]
            step["dark"] = bool(dice.random() < 0.4)
            clash = guards.meet(site.id, pack, step["dark"])
            step["clash"] = clash and [clash.squads, clash.killed, clash.wounded, clash.won, len(clash.slain), len(clash.fled), len(clash.left), clash.change,
                                       [round(clash.hurt[u], 6) for u in sorted(clash.hurt)], clash.log]
    except ShopError:
        pass
    step["news"] = rep.news()
    step["after"] = [[round(rep.people(p), 4) for p in ("human", "dwarf", "elf", "yao", "half", "goblin", "kobold")], [round(rep.faction(k), 4) for k in keys],
                     [guards.standing(s.id) for s in some], [guards.ready(s.id) for s in some], round(rep.quarter(site.id), 4), sorted(rep.joined.values()),
                     [rep.rank(k) for k in keys], [rep.wage(k) for k in keys], sum(m.gold for m in party.members), round(rep.toll(), 4)]
    steps.append(step)
out.write_text(json.dumps({"seed": seed, "side": world.config.width, "halls": {str(k): list(v) for k, v in halls(world).items()}, "some": [s.id for s in some],
                           "steps": steps, "benefits": [rep.benefit(k, 2) for k in keys]}))
print(len(steps), "deeds,", sum(s["what"] == "guards" and bool(s["clash"]) for s in steps), "clashes")
