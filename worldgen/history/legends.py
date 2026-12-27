"""Legends reader: turns the linked history objects into readable text.

Pure presentation. Everything it prints is looked up in the World; nothing is
generated here, so the same question always gets the same answer.
"""
from __future__ import annotations

from ..data.races import RACE_BY_KEY
from ..data.relations import quarter_name


def _years(start, end) -> str:
    return f"{start} to {end}" if end is not None else f"since {start}"


def figure_line(world, fid: int) -> str:
    f = world.figures[fid]
    life = f"born {f.born}" + (f", died {f.died} ({f.death_cause})" if f.died is not None else "")
    title = "".join(f", {t}" for t in f.titles)
    return f"{f.name} (\"{f.meaning}\"){title}; {f.role}, {' and '.join(f.traits)}; {life}"


def biography(world, fid: int) -> str:
    f = world.figures[fid]
    out = [figure_line(world, fid)]
    if f.parents:
        out.append("  child of " + " and ".join(world.figures[p].name for p in f.parents))
    if f.children:
        out.append("  children: " + ", ".join(world.figures[c].name for c in f.children))
    if f.buried_at is not None:
        out.append(f"  buried in {world.sites[f.buried_at].name}")
    out += [f"  {world.events[e].year}: {world.events[e].text}" for e in f.events]
    return "\n".join(out)


def artifact_line(world, aid: int) -> str:
    a = world.artifacts[aid]
    maker = world.figures[a.maker].name if a.maker is not None else ("the Ancients" if a.civ_id is None else "unknown hands")
    where = (f"carried by {world.figures[a.holder].name}" if a.holder is not None
             else f"{'lost' if a.lost else 'kept'} in {world.sites[a.site_id].name}")
    power = f"; it {a.powers[0]}" if a.powers else ""
    shows = f"; it shows: {world.events[a.depicts].text}" if a.depicts is not None else ""
    return f"{a.name} (\"{a.meaning}\"), {a.kind} of {a.material}, made {a.made} by {maker}{power}; {where}{shows}"


def book_line(world, bid: int) -> str:
    b = world.books[bid]
    state = "destroyed" if b.destroyed else "lost, copies lie in " + ", ".join(world.sites[c].name for c in b.copies) \
        if b.lost else f"{len(b.copies)} " + ("copy" if len(b.copies) == 1 else "copies")
    return f"\"{b.title}\" ({b.native_title}), {b.form} by {world.figures[b.author].name}, {b.year}, in {b.language}; {state}"


def describe_civ(world, cid: int) -> str:
    c = world.civilizations[cid]
    race = RACE_BY_KEY[c.race]
    out = [f"{c.name} (\"{c.meaning}\"), {race.name}, {c.government}, {_years(c.founded, c.fallen)}"]
    if c.fallen is not None:
        out.append(f"  fell: {c.fall_cause}")
    else:
        out.append(f"  {len(c.sites)} settlements, {c.population} people, capital {world.sites[c.capital].name}")
        out.append(f"  ruled by {figure_line(world, c.ruler)}")
    faith = world.religions[c.religion]
    gods = ", ".join(f"{world.deities[d].name} {world.deities[d].epithet}" for d in faith.deities)
    out.append(f"  faith: {faith.name} ({gods})" + (f"; tenets: {'; '.join(faith.tenets)}" if faith.tenets else ""))
    out.append(f"  tongue: {c.language}; knows: {', '.join(c.techs) or 'nothing yet'}")
    out.append(f"  rulers: {', '.join(world.figures[r].name for r in c.rulers)}")
    return "\n".join(out)


def chronicle(world, cid: int | None = None) -> list[str]:
    return [f"{e.year:>5}  {e.text}" for e in world.events if cid is None or cid in (e.civ_id, e.other_civ)]


def describe_site(world, sid: int, levels: bool = True) -> str:
    s = world.sites[sid]
    if s.kind == "lair":                                 # a hole in the ground: no plan, no history
        return f"{s.name}, lair, {s.notes}"
    plan = world.site_plan(sid)
    head = f"{s.name}" + (f" (\"{s.meaning}\")" if s.meaning else "") + f", {plan.kind}, {plan.style} of {plan.material}"
    out = [head + f", founded {s.founded}" + (f", ruined {s.ruined}: {s.notes}" if s.ruined is not None else f", {s.population} people")]
    if s.resources:
        out.append("  goods: " + ", ".join(s.resources))
    if plan.features:
        out.append("  " + "; ".join(plan.features))
    for r in plan.rooms:
        extra = [*r.features]
        extra += [f"holds {artifact_line(world, a)}" for a in r.artifacts]
        extra += [f"book {book_line(world, b)}" for b in r.books]
        extra += [f"tomb of {world.figures[t].name}" for t in r.tombs]
        out.append(f"  level {r.level:+d}  {r.kind:<16} {r.condition:<10}" + ("  " + "; ".join(extra) if extra else ""))
    if levels:
        for level in plan.levels:
            rows = [row for row in plan.grid(level) if row.strip()]
            out += [f"  -- level {level:+d} --"] + ["  " + row for row in rows]
    return "\n".join(out)


def _people(world, s) -> str:
    if len(s.residents) < 2:
        return f"{s.population} people"
    return f"{s.population} people (" + ", ".join(f"{n} {RACE_BY_KEY[r].name}" for r, n in s.residents.items()) + ")"


def settlements(world, cid: int | None = None) -> str:
    """The living places of each realm: its towns with their villages, farms and mines."""
    out = []
    for c in world.civilizations:
        if c.fallen is not None or (cid is not None and c.id != cid):
            continue
        sites = [world.sites[i] for i in c.sites]
        out.append(f"{c.name} ({RACE_BY_KEY[c.race].name}): {c.population} people in {len(sites)} places")
        for s in sites:
            if s.parent is not None:
                continue
            mixed = (", mixed" if s.mixed else "") + (f", with a {quarter_name(s)}" if s.quarter else "")
            out.append(f"  [{s.id}] {s.name}, {s.kind} ({s.rank}{mixed}), {_people(world, s)}")
            for d in world.settlements_of(s.id):
                out.append(f"      [{d.id}] {d.name}, {d.subtype}, {d.population} people: {', '.join(d.resources)}")
    return "\n".join(out)


def overview(world) -> str:
    out = ["== Peoples =="] + [describe_civ(world, c.id) for c in world.civilizations]
    out += ["== Settlements ==", settlements(world)]
    out.append("== Wars ==")
    out += [f"  {w.name}, {_years(w.start, w.end)}: {world.civilizations[w.attacker].name} against "
            f"{world.civilizations[w.defender].name} {w.cause}; {w.outcome or 'undecided'}" for w in world.wars]
    out.append("== Ruins ==")
    out += [f"  [{s.id}] {s.name} (\"{s.meaning}\"), {s.original_kind}, ruined {s.ruined}: {s.notes}"
            for s in world.sites if s.ruined is not None]
    out.append("== Artifacts ==")
    out += ["  " + artifact_line(world, a.id) for a in world.artifacts]
    out.append("== Lost books ==")
    out += ["  " + book_line(world, b.id) for b in world.books if b.lost]
    return "\n".join(out)
