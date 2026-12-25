"""A party on autopilot: explores a dungeon floor by floor. For tests, balance runs and the demo."""
from __future__ import annotations

from .delve import DIRECTIONS, Delve, Note
from ..play.rest import REST_RULES
from ..play.supplies import portions


def _hurt(delve: Delve) -> float:
    alive = delve.alive
    return 1.0 - sum(m.hp for m in alive) / max(1, sum(m.max_hp for m in alive))


def autoplay(delve: Delve, max_steps: int = 4000, floors: int | None = None, rest: bool = True,
             turn_back: int = 2) -> list[Note]:
    """Explore until the dungeon is done (``floors`` deep, default all of it), the party falls or
    ``max_steps`` actions are used. The party fights on autopilot, opens every chest, drinks when
    hurt, sleeps when badly hurt (without supplies: only while that still helps) and leaves by the stairs when it has seen everything or ``turn_back`` members are dead."""
    log: list[Note] = []
    goal = min(floors or delve.dungeon.depth, delve.dungeon.depth)
    visited = {d: set() for d in delve.state}
    searched = {d: set() for d in delve.state}
    tries: dict = {}
    heading: dict = {}
    leaving = False

    def act(notes):
        log.extend(notes)
        while delve.fight is not None:
            delve.fight.run()
            log.extend(delve.after_fight())

    for _ in range(max_steps):
        if delve.over:
            break
        f, st, pos = delve.floor, delve.here, delve.pos
        seen_here, done = visited[delve.depth], searched[delve.depth]
        seen_here.add(pos)
        acts = delve.actions()
        key = (delve.depth, pos)
        if len(delve.members) - len(delve.alive) >= turn_back:
            leaving = True                              # carry the fallen out
        if rest and delve.clock is not None and _hurt(delve) > (0.35 if portions(delve.party) else 1.0 - REST_RULES.hungry_hp + 0.05) and tries.get("camp", 0) < 12 * goal:
            tries["camp"] = tries.get("camp", 0) + 1
            act(delve.camp())
            continue
        if "portal" in acts and (leaving or delve.beaten == delve.dungeon.depth):
            act(delve.leave())
            continue
        if "drink" in acts and (_hurt(delve) > 0.2 or f.fountains[pos].id not in st.tasted) \
                and not (f.fountains[pos].id in st.tasted and f.fountains[pos].kind in ("poison", "stupor")) \
                and tries.get(("drink", key), 0) < 2:
            tries[("drink", key)] = tries.get(("drink", key), 0) + 1
            act(delve.drink())
            continue
        if "open chest" in acts and tries.get(("chest", key), 0) < 8:
            n = tries[("chest", key)] = tries.get(("chest", key), 0) + 1
            c = f.chests[pos]
            if c.id not in st.inspected:
                act(delve.inspect_chest())
            elif "disarm chest" in acts and st.inspected.get(c.id) and n <= 3:
                act(delve.disarm_chest())
            elif "pick lock" in acts:
                act(delve.pick_lock() if n <= 5 else delve.force_lock())
            else:
                act(delve.open_chest())
            continue
        for name, limit in (("disarm trap", 3), ("pick door", 3), ("force door", 6)):
            if name in acts and tries.get((name, key), 0) < limit:
                tries[(name, key)] = tries.get((name, key), 0) + 1
                act(delve.do(name))
                break
        else:
            if pos not in done and (pos[0] + pos[1]) % 3 == 0 and not leaving:
                done.add(pos)
                act(delve.search())
                continue
            known = [p for p in st.seen if delve.passable(*p) and p not in seen_here]
            boss_open = f.boss is None or f.boss in st.cleared
            lost = leaving and pos != f.up and pos != delve.portal and not delve.path_to(f.up)     # a teleporter took them off the map
            if known and (lost or not leaving):
                if heading.get(delve.depth) not in known:   # keep a goal until it is reached, or two would pull in turns
                    heading[delve.depth] = min(known, key=lambda p: (abs(p[0] - pos[0]) + abs(p[1] - pos[1]), p))
                target = heading[delve.depth]
                path = delve.path_to(target)
                if not path:
                    seen_here.add(target)
                    continue
            elif not leaving and delve.depth < goal and f.down and boss_open and (pos == f.down or delve.path_to(f.down)):
                if pos == f.down:
                    act(delve.descend())
                    continue
                path = delve.path_to(f.down)
            else:
                leaving = True
                way = delve.portal if delve.portal and delve.path_to(delve.portal) else f.up
                path = delve.path_to(way)
                if not path:
                    if pos != f.up:
                        break
                    act(delve.ascend())
                    continue
            before = delve.pos
            act(delve.move(*path[0]))
            if delve.pos == before and not delve.over:      # stopped by a trap just noticed, or a locked door
                seen_here.add((before[0] + path[0][0], before[1] + path[0][1])) if not delve.actions() else None
    return log


__all__ = ["autoplay", "DIRECTIONS"]
