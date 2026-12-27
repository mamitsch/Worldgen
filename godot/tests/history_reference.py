"""Writes the history the Python game makes of a seed, for ``history_compare.gd``: python godot/tests/history_reference.py OUT SEED SIZE"""
import json
import sys
from dataclasses import asdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from worldgen import WorldConfig, generate_world  # noqa: E402

out, seed, size = Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3]


def lists(w) -> dict:
    return {
        "events": [[e.year, e.kind, e.text, e.cause] for e in w.events],
        "sites": [[s.name, s.meaning, s.kind, s.original_kind, s.x, s.y, s.civ_id, s.founded, s.ruined, s.population, s.peak_population, s.race, s.style,
                   s.defenses, s.resources, s.religion, s.notes, len(s.owners)] for s in w.sites],
        "realms": [[c.name, c.meaning, c.race, c.founded, c.fallen, c.capital, c.population, c.peak_population, c.wealth, c.religion, c.techs, c.domains, c.ruler,
                    sorted(c.relations.items())] for c in w.civilizations],
        "figures": [[f.name, f.meaning, f.role, f.born, f.died, f.death_cause, f.traits, f.skill, f.renown, f.buried_at, f.titles, f.site_id] for f in w.figures],
        "artifacts": [[a.name, a.kind, a.material, a.made, a.powers, a.holder, a.site_id, a.lost, a.depicts, a.history] for a in w.artifacts],
        "books": [[b.title, b.native_title, b.form, b.year, b.copies, b.lost] for b in w.books],
        "routes": [[r.a, r.b, r.opened, r.closed, r.mode, r.cost, r.goods_ab, r.goods_ba, [y * w.config.width + x for x, y in r.path]] for r in w.trade_routes],
        "wars": [[x.name, x.attacker, x.defender, x.start, x.end, x.cause, x.outcome, x.battles] for x in w.wars],
        "faiths": [[r.name, r.deities, r.founded, r.tenets, r.sites] for r in w.religions],
        "gods": [[d.name, d.epithet, d.spheres, d.kind] for d in w.deities],
        "houses": [[d.name, d.meaning, d.founded, d.ended, d.end_cause, d.rulers, d.members] for d in w.dynasties]}


doc = {"seed": seed, "side": WorldConfig.preset(size).width, "history": lists(generate_world(WorldConfig.preset(size, seed=seed), until="history"))}
out.write_text(json.dumps(doc))
