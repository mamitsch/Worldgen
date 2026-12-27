"""Writes fights as the Python game fights them, for ``fight_compare.gd``:

    python godot/tests/fight_reference.py OUT.json [SEED] [FIGHTS]

In every other one the heroes follow orders drawn from what the game allows, otherwise everybody acts on their own.
"""
import json
import random
import sys
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from worldgen import rpg  # noqa: E402
from worldgen.core import py_rng  # noqa: E402
from worldgen.data import fauna  # noqa: E402
from worldgen.data.aspects import ASPECTS, STEEPED  # noqa: E402
from worldgen.data.lore import called  # noqa: E402
from worldgen.play import rest, supplies  # noqa: E402
from worldgen.play.clock import GameClock  # noqa: E402
from worldgen.rpg import beasts, combat, items, lineage, loot  # noqa: E402
from worldgen.rpg.monsters import MonsterTemplate, varied  # noqa: E402
from worldgen.words import plural  # noqa: E402

LOOKS = ["human", "dwarf", "elf", "half_dwarf", "half_elf"] + [f"{p}:{b.key}" for p in ("yao", "half_yao") for b in lineage.BLOODLINES]
TAMING = "tame" in sys.argv         # only beasts that can be tamed
BOSS = {"deathless": True, "actions": 2, "resolve": 40, "rally": ("fury", "haste", "shelter", "mend", "brood")}


def hero_state(m) -> dict:
    return {"name": m.name, "level": m.level, "hp": m.hp, "stamina": m.stamina, "sp": m.sp, "conditions": {k: [c.turns, c.strength] for k, c in m.conditions.items()},
            "skills": {k: v for k, v in m.skills.items() if v}, "gold": m.gold, "xp": m.xp, "inventory": [i.key for i in m.inventory], "ammo": m.ammo,
            "equipment": {k: v.key for k, v in m.equipment.items() if v}}


def order_for(enc, m, rng):
    """One of the things a player could do now, by the same dice as in ``fight_compare.gd``."""
    o = enc.options(m)
    can = [("fight", i) for i in o["attack_groups"]] + [("spell", i) for i in range(len(o["spells"]))] * 2 + [("item", i) for i in range(len(set(o["items"])))] \
        + [("equip", 0)] * bool(o["equip"]) + [(k, 0) for k in ("hide", "breathe", "dispel", "berserk") if o[k]] + [("tame", i) for i in o["tame"]] * 3 + [("parry", 0)]
    if rng.random() < 0.04:
        return combat.Flee()
    kind, i = rng.choice(can)
    group = rng.randint(0, len(enc.monsters.live_groups()) - 1)
    if kind == "spell":
        s = o["spells"][i]
        return combat.Cast(s["key"], rng.randint(1, s["max_power"]), group if s["target"] != "ally" else enc.members[rng.randint(0, len(enc.members) - 1)])
    if kind == "item":
        return combat.UseItem(list(dict.fromkeys(o["items"]))[i], group)
    return {"fight": lambda: combat.Attack(i), "berserk": lambda: combat.Attack(group, berserk=True), "equip": lambda: combat.Equip(o["equip"][0]),
            "hide": combat.Hide, "breathe": lambda: combat.Breathe(group), "dispel": lambda: combat.Dispel(group), "tame": lambda: combat.Tame(i), "parry": combat.Defend}[kind]()


def fight(i: int, seed: int, species: list) -> dict:
    dice = random.Random(seed * 100003 + i)
    level = dice.choice((1, 1, 2, 3, 5, 8, 12, 17, 23, 30, 40, 48))
    who = [[f"Hero {k}", dice.choice(LOOKS), dice.choice(rpg.CLASSES).key] for k in range(dice.choice((1, 3, 4, 6, 6, 6)))]
    heroes = [rpg.create_character(n, look, c, rpg.CLASS_BY_KEY[c].sex or "male", seed=seed) for n, look, c in who]
    for h in heroes:
        if level > 1:
            h.rise_to(level)
            for want in ("weapon", "armor", "shield", "accessory", "wand", "potion", "scroll", "bomb"):
                it, n = loot.random_item(level, random.Random(f"{seed} {i} {h.name} {want}"), kinds=(want,), cursed=want != "weapon")
                h.give(it, n)
                if it.slot and not it.cursed:
                    try:
                        h.equip(it)
                    except ValueError:
                        pass
    foes = []
    near = [c for c in species if abs(c.level - level) <= 4 + level // 4 and (not TAMING or c.key in beasts.KIND_OF)] or species
    for _ in range(dice.choice((1, 1, 2, 3, 4))):
        c = dice.choice(near)
        lv = max(1, level + dice.randint(-2, 2))
        aspect = dice.choice(ASPECTS).key if c.key in STEEPED and dice.random() < 0.5 else ""
        foes += [[c.key, lv, aspect]] * dice.randint(1, max(1, min(6, c.group[1])))
    boss = i % 5 == 4
    party = rpg.Party(heroes)
    party.lit = dice.random() < 0.7
    row = {"party": who, "level": level, "gear": [[[k.key for k in h.inventory], dict(h.ammo), {s: k.key for s, k in h.equipment.items() if k}] for h in heroes],
           "foes": foes, "boss": boss, "seed": seed * 1000 + i, "dark": dice.choice((0, 0, 1, 2)), "unlit": not party.lit, "surprised": dice.random() < 0.2,
           "award": i % 3 > 0, "orders": i % 2 == 1}
    templates = [varied(MonsterTemplate.from_creature(fauna.BY_KEY[k], level=lv), a) for k, lv, a in foes]
    if boss:
        templates[0] = replace(templates[0], key=templates[0].key + "_boss", temperament=templates[0].nature, **BOSS)
    row["templates"] = [[t.key, t.name, t.level, list(t.kinds), t.size, str(t.hp), t.ac, t.speed, t.xp, t.resist, t.nature,
                         [[a.mode, str(a.damage), a.attacks, a.condition or "", a.chance, a.realm or "", a.area] for a in t.attacks]] for t in templates]
    enc = combat.encounter_from_creatures(party, templates, seed=row["seed"], dark=row["dark"], surprised=row["surprised"], award_xp=row["award"])
    rng = py_rng("orders", row["seed"])
    while not enc.winner and enc.round_no < 40:
        enc.round({m: order_for(enc, m, rng) for m in enc.members if m.can_act} if row["orders"] else None)
    r = enc.result
    row["log"] = [[e.kind, e.actor.name if e.actor else "", e.target.name if e.target else "", int(e.amount), e.text] for e in enc.events]
    row["tamed"] = [[b.name, b.blood, b.level, b.hp, b.sex, b.master, b in party.members] for b in r.tamed] if r else []
    row |= {"winner": enc.winner or "", "rounds": enc.round_no, "each": r.xp_each if r else 0, "gold": r.gold if r else 0,
            "loot": [[it.key, n, w.name if w else ""] for it, n, w in r.loot] if r else [], "after": json.loads(json.dumps([hero_state(m) for m in heroes])),
            "flee": [enc.would_follow(t) for t in enc.monsters.actors]}
    if any(m.alive for m in heroes):                      # and a night in the open, with more or fewer supplies
        clock = GameClock(480 + i * 97)
        supplies.stow(party, rpg.ITEM_BY_KEY["supplies"], i % 9)
        night = rest.camp(party, clock, danger=level)
        row["night"] = {"from": 480 + i * 97, "supplies": i % 9, "log": night.log, "fed": clock.fed_hours, "after": json.loads(json.dumps([hero_state(m) for m in heroes]))}
    return row


def made_things(seed: int) -> list:
    """Finds of every level, made pieces among them."""
    from gameui.party import describe_item
    out = []
    for k in range(400):
        it, n = loot.random_item(1 + k % 50, py_rng("find", seed, k))
        out.append([it.key, n, it.name, it.value, it.level, str(it.damage or ""), it.to_hit, it.ac, it.crit, it.weight, [list(m) for m in it.mods], [list(m) for m in it.rune], describe_item(it)])
    return out


def main() -> None:
    out, seed, n = Path(sys.argv[1]), int(sys.argv[2]) if len(sys.argv) > 2 else 7, int(sys.argv[3]) if len(sys.argv) > 3 else 200
    known = {s["key"] for s in json.loads((ROOT / "godot/data/fauna.json").read_text())["species"]}
    species = [c for c in fauna.FAUNA if c.key in known]
    rows = [fight(i, seed, species) for i in range(n)]
    out.write_text(json.dumps({"seed": seed, "fights": rows, "finds": made_things(seed), "plurals": {called(c.key).title(): plural(called(c.key).title()) for c in species}}))
    kinds = {}
    for r in rows:
        kinds[r["winner"]] = kinds.get(r["winner"], 0) + 1
    print(len(rows), "fights:", kinds, len({e[0] for r in rows for e in r["log"]}), "kinds of events")


if __name__ == "__main__":
    main()
