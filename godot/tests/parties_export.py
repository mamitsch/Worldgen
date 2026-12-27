"""Well-equipped parties of every level for ``blocks.gd``: those of ``tools/balance/career.py`` as the Godot game keeps heroes.

    python godot/tests/parties_export.py OUT.json CAREER.pkl ...
"""
import json
import pickle
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "balance"))
from common import refresh  # noqa: E402

KEPT = ["name", "race", "cls_key", "sex", "level", "xp", "hp", "max_hp", "stamina", "conditions", "blood", "blood_stage", "techniques", "body_steps", "body_hp",
        "body_sp", "attributes", "skills", "tiers", "branches", "roots", "element", "path", "insights", "spells", "sp", "ammo", "loaded", "gold", "skill_points",
        "spell_picks", "bonus_points", "miss_chance", "highest_level", "past_classes"]


def keep(h) -> dict:
    out = {}
    for k in KEPT:
        v = getattr(h, k)
        if k in ("insights", "spells"):
            v = {x: True for x in sorted(v)}
        elif k == "roots":
            v = [r or "" for r in v]
        elif k in ("blood", "element", "path", "loaded") and v is None:
            v = ""
        out[k] = v
    out["conditions"] = {}
    out["equipment"] = {k: v.key for k, v in h.equipment.items() if v}
    out["inventory"] = [i.key for i in h.inventory]
    return out


def main() -> None:
    careers = []
    for path in sys.argv[2:]:
        by_level = {}
        for level, blob in pickle.loads(Path(path).read_bytes()).items():
            party = pickle.loads(blob)
            refresh(party)
            by_level[level] = [keep(m) for m in party.members if hasattr(m, "roots")]
        careers.append(by_level)
    Path(sys.argv[1]).write_text(json.dumps(careers))
    print(len(careers), "careers,", [len(c) for c in careers], "levels")


main()
