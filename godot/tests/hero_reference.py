"""Writes heroes of every people and class as the Python game makes and grows them, for ``hero_compare.gd``:

    python godot/tests/hero_reference.py OUT.json [SEED]
"""
import copy
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from worldgen import rpg  # noqa: E402
from worldgen.rpg import bags, lineage  # noqa: E402


def digest(h) -> dict:
    s = bags.space(h)
    return copy.deepcopy({
        "level": h.level, "hp": h.max_hp, "stamina": h.max_stamina, "attributes": h.attributes, "skills": {k: v for k, v in h.skills.items() if v},
        "tiers": {k: v for k, v in h.tiers.items() if v}, "branches": h.branches, "roots": [r or "" for r in h.roots], "element": h.element or "",
        "path": h.path or "", "blood": h.blood or "", "stage": h.blood_stage, "techniques": h.techniques, "spells": sorted(h.spells), "sp": h.sp,
        "equipment": {k: v.key for k, v in h.equipment.items() if v}, "inventory": [i.key for i in h.inventory], "ammo": h.ammo, "gold": h.gold,
        "points": h.skill_points, "picks": h.spell_picks, "miss": h.miss_chance, "xp": h.xp, "ac": h.armor_class(),
        "resist": [h.resist(r) for r in rpg.REALMS], "load": round(h.load, 3), "capacity": h.carrying_capacity, "slots": [s.used, s.slots],
        "attacks": [[p.name, str(p.dice), round(h.to_hit_base() + p.to_hit, 3), p.attacks, p.swings, int(p.reach), p.crit, p.condition or "", p.chance,
                     p.realm or "", p.stamina] for p in h.attack_profiles()],
        "options": [o["key"] + "|" + o["name"] + "|" + o["text"] for o in h.body_options()], "body": h.body_obstacle() or "",
        "obstacles": {k.key: h.tier_obstacle(k.key) or "" for k in rpg.SKILLS}, "higher": getattr(h.higher_dao, "key", h.higher_dao) or "",
        "learnable": [x.key for x in h.learnable_spells()], "regen": h.regen(), "sight": h.sight, "abilities": sorted(h.abilities),
        "power": [h.power_limit(rpg.SPELL_BY_KEY[k]) for k in sorted(h.spells)], "crit": h.killing_blow(True), "stealth": h.stealth,
        "mods": {k: h.spell_mods(rpg.SPELL_BY_KEY[k]) for k in sorted(h.spells)}, "room": bags.room_for(h, rpg.ITEM_BY_KEY["torch"]),
    })


def main() -> None:
    out, seed = Path(sys.argv[1]), int(sys.argv[2]) if len(sys.argv) > 2 else 7
    looks = ["human", "dwarf", "elf", "half_dwarf", "half_elf", "yao", "half_yao"] + [f"{p}:{b.key}" for p in ("yao", "half_yao") for b in lineage.BLOODLINES]
    rows = []
    for i, who in enumerate(looks):
        for j, c in enumerate(rpg.CLASSES):
            sex = c.sex or ("female", "male")[(i + j) % 2]
            h = rpg.create_character(f"Hero {i}", who, c.key, sex, seed=seed)
            row = {"name": h.name, "people": who, "cls": c.key, "sex": sex, "seed": seed, "steps": [digest(h)]}
            for to in (4, 9, 16, 27, 45):
                if to > 9 and (i + j) % 3:
                    break
                h.rise_to(to)
                row["steps"].append(digest(h))
            rows.append(row)
            if (i + j) % 4 == 0:                             # the way of a hero without a trainer
                h = rpg.create_character(f"Wanderer {i}", who, c.key, sex, seed=seed)
                row = {"name": h.name, "people": who, "cls": c.key, "sex": sex, "seed": seed, "xp": [3000, 60000, 900000], "steps": [digest(h)]}
                for xp in row["xp"]:
                    h.gain_xp(xp)
                    row["steps"].append(digest(h))
                rows.append(row)
    party = rpg.create_party(json.loads((Path(__file__).resolve().parents[1] / "data/rpg.json").read_text())["party"], seed=seed)
    out.write_text(json.dumps({"seed": seed, "heroes": rows, "party": [digest(m) for m in party.members]}))
    print(len(rows), "heroes")


if __name__ == "__main__":
    main()
