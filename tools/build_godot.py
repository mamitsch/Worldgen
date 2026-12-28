"""Carries content of the Python game over to the Godot version: tables as JSON, and pictures of the ink painter as PNG.

    python tools/build_godot.py            # godot/data/*.json and godot/art/*.png

The tables and the painter's code stay the single source. Run this again after changing one of them.
"""
from __future__ import annotations

import json
import math
import os
import sys
from dataclasses import asdict
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402
import pygame  # noqa: E402

import scrub  # noqa: E402
import water_plants  # noqa: E402

from gameui import art, brush, crawl, folk, ink, mapview, party  # noqa: E402
from worldgen import language as L  # noqa: E402
from worldgen.data import behavior as B  # noqa: E402
from worldgen.data import fauna as A  # noqa: E402
from worldgen.data import flora as F  # noqa: E402
from worldgen.data import materials as M  # noqa: E402
from worldgen.data import relations as R  # noqa: E402
from worldgen.data import factions  # noqa: E402
from worldgen.data.cultures import CULTURES  # noqa: E402
from worldgen.data.aspects import ASPECTS, STEEPED  # noqa: E402
from worldgen.data.lore import about, called  # noqa: E402
from worldgen.data.lore import folk as folk_name  # noqa: E402
from worldgen.data import reagents  # noqa: E402
from worldgen.data.reagents import GRADES  # noqa: E402
from worldgen.data.trophies import PURSE_KINDS, PURSES  # noqa: E402
from worldgen.data.reagents import FAMILY_OF  # noqa: E402
from worldgen.data.races import COURTS, RACES, REALM_FOUNDERS, RETIRED  # noqa: E402
from worldgen.dungeon import delve, gen, themes  # noqa: E402
from worldgen.dungeon.trials import BANDS, SPIRITS  # noqa: E402
from worldgen.history import sim as H  # noqa: E402
from worldgen import WorldConfig, rpg, voxel, words  # noqa: E402
from worldgen.play import gather, reputation, rest, services, shops, supplies  # noqa: E402
from worldgen.rpg import bags, beasts, branches, character, classes, dao, fate, forge, items, legends, lineage, loot, monsters, rally, rules, skills, spells, tiers, treasures  # noqa: E402
from worldgen.play.trainers import _SPHERES  # noqa: E402
from worldgen.rpg.monsters import MonsterTemplate  # noqa: E402
from worldgen.stages.settlements import PASTURES, PONDS  # noqa: E402

OUT = ROOT / "godot"
CELL = 128                                      # pixels per side of a picture in the atlas; shown at 16 to 80
COLUMNS = 16
MARK_KINDS = ("tuft", "mire", "wave", "sand", "stone", "crack", "snow", "paving", "glow")
SITES = {"farm": ("farm", "hamlet", False), "mine": ("mine", "hamlet", False), "ruin": ("town", "", True), "vault": ("precursor_vault", "", False), "lair": ("lair", "", False),
         "stronghold": ("stronghold", "stronghold", False)} | {
    f"{what}/{rank}": (kind, rank, False) for what, kind in (("capital", "capital"), ("place", "town")) for rank in ("city", "town", "village")}      # name -> kind, rank, ruined


def write(name: str, data) -> None:
    (OUT / "data" / name).write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def shape_of(sp: F.Species) -> tuple[str, tuple | None]:
    """The picture of a species, as ``art._ink_plant`` picks it."""
    h = art._hash(sp.key)
    if sp.key in scrub.EDIBLE:
        return scrub.EDIBLE[sp.key], None
    if sp.kind == "tree":
        return ("pine" if sp.key in art._PINES else "tree_blossom" if sp.key in art._BLOSSOMS else art._TREE_OF.get(sp.key, "tree_broad")), None
    if sp.key in art._REEDS:
        return "reed", None
    if sp.key in art._BLOOMS:
        return "flower", ((206, 132, 150), (150, 140, 206), (220, 180, 90), (140, 176, 206))[h % 4]
    if sp.kind == "shrub":
        return ("shrub" if h % 2 else "shrub2"), None
    if sp.kind == F.FUNGUS_TREE:
        return "fungus", None
    return (sp.kind if sp.kind in ("moss", "fungus") else "herb"), None


def peoples() -> None:
    """Peoples, tongues, and what the history stage draws from."""
    sounds = {k: asdict(p) for k, p in L.PHONOLOGIES.items()}
    folk = [r.key for r in RACES if r.civilized]
    write("peoples.json", {
        "races": [asdict(r) | {"folk": folk_name(r.key)} for r in RACES], "cultures": {c.race: asdict(c) for c in CULTURES},
        "founders": REALM_FOUNDERS, "retired": sorted(RETIRED), "courts": COURTS,
        "sounds": sounds, "eastern": {k: asdict(p) for k, p in L.EASTERN.items()}, "sound": asdict(L._DEFAULT),
        "nature": L.NATURE, "quality": L.QUALITY, "place": L.PLACE, "person": L.PERSON, "object": L.OBJECT, "landscape": L.LANDSCAPE,
        "spheres": L.SPHERES, "epithet": L._EPITHET,
        "relations": {f"{a}|{b}": n for a in folk for b in folk if (n := R.relations_at_first(a, b))},
        "hated": [f"{a}|{b}" for a in folk for b in folk if R.between(a, b) == R.HATED],
        "compatible": {f"{a}|{b}": R.compatibility(a, b) for a in folk for b in folk}, "mixing": R.MIXING, "halves": R.HALVES,
        "great": {r.key: R.great(r.key) for r in RACES}, "pond_farms": sorted(PONDS), "pasture_farms": sorted(PASTURES)})
    write("history.json", {
        "traits": H._TRAITS, "site_cap": H._SITE_CAP, "travel": H._TRAVEL, "goods": H._GOODS, "metals": H._METALS, "fine": H._FINE,
        "default_material": H._DEFAULT_MATERIAL, "arcane": H._ARCANE, "landscape_sphere": H._LANDSCAPE_SPHERE, "powers": H._POWERS,
        "device_powers": H._DEVICE_POWERS, "tenets": H._TENETS, "ailments": H._AILMENT, "techs": [asdict(t) for t in H.TECHS],
        "starfarer_techs": H._STARFARER_TECHS, "chances": H._BASE_CHANCES})
    # what each rock can carry, for the mines of a countryside
    rocks = [m for m in M.MATERIALS if m.cls in M.LAYER_CLASSES]
    ores = []
    for m in M.DEPOSIT_MATERIALS:
        weight = {r.key: max(ws) for r in rocks if (ws := [o.weight for o in m.occurrences if o.form in M.UNDERGROUND_FORMS and M.host_matches(o.host, r)])}
        if weight:
            ores.append({"key": m.key, "gem": m.cls == M.GEM, "arcane": m.cls == M.ARCANE, "worth": 0.4 + 0.25 * math.log1p(m.value), "yields": m.yields, "min_flux": m.min_flux,
                         "alignment": m.alignment, "depth": m.depth, "abundance": m.abundance, "affinity": m.affinity, "weight": weight})
    write("ores.json", ores)


def houses() -> None:
    """Colours of roofs and fields."""
    roof = lambda colour: brush.pale(colour, 0.55, 0.66)
    meadows = ("pasture", "livestock", "fallow", "honey")
    colours = mapview._FIELD_COLOUR | {"": (150, 160, 80)}      # "": any other crop
    write("houses.json", {
        "roofs": {r.key: roof(mapview._HOME_ROOFS[sum(map(ord, r.key)) % len(mapview._HOME_ROOFS)]) for r in RACES},
        "roles": {k: roof(v) for k, v in mapview.ROLE_COLOUR.items()}, "quarters": {k: roof(v) for k, v in mapview.QUARTER_ROOFS.items()},
        "ruin": ink.tint((120, 110, 100)),
        "fields": {k: {"tint": ink.tint(v), "crop": brush.pale(v, 0.6, 0.56), "grows": k not in meadows} for k, v in colours.items()}})


def atlas(name: str, pictures: list, places: dict) -> None:
    """Pictures in one sheet, and where each lies."""
    rows = -(-len(pictures) // COLUMNS)
    sheet = pygame.Surface((COLUMNS * CELL, rows * CELL), pygame.SRCALPHA)
    for i, p in enumerate(pictures):
        assert p.get_size() == (CELL, CELL), (list(places)[i], p.get_size())
        sheet.blit(p, (i % COLUMNS * CELL, i // COLUMNS * CELL))
    pygame.image.save(sheet, str(OUT / "art" / f"{name}.png"))
    write(f"{name}.json", {"cell": CELL, "columns": COLUMNS, "places": places})


def edges() -> None:
    """The back and the belly of every creature that an element can steep, for the signs on them: [left, right, heights of the back,
    heights of the belly] in parts of the picture, see ``view/signs.gd``."""
    table = {}
    sheet = pygame.surfarray.array_alpha(pygame.image.load(OUT / "art" / "creatures.png"))
    places = json.loads((OUT / "data" / "creatures.json").read_text(encoding="utf-8"))["places"]
    for key in sorted(STEEPED):
        x, y = places[key] % COLUMNS * CELL, places[key] // COLUMNS * CELL
        solid = sheet[x:x + CELL, y:y + CELL] > 110
        solid[1:-1] &= solid[:-2] | solid[2:]                  # no lone hairs
        across = np.nonzero(solid.sum(1) > 2)[0]
        left, right = int(across[0]), int(across[-1])
        back, belly = [], []
        for x in np.linspace(left, right, 25):
            rows = np.nonzero(solid[max(0, int(x) - 1):int(x) + 2].any(0))[0]
            if not len(rows):                                  # a gap between two parts
                back.append(back[-1]), belly.append(belly[-1])
                continue
            back.append(round(float(rows[0]) / CELL, 3)), belly.append(round(float(rows[-1] + 1) / CELL, 3))
        table[key] = [round(left / CELL, 3), round((right + 1) / CELL, 3), back, belly]
    rows = ",\n".join(f"{json.dumps(k)}: {json.dumps(v)}" for k, v in table.items())
    (OUT / "data" / "edges.json").write_text("{\n" + rows + "\n}\n", encoding="utf-8")


def creatures() -> None:
    """Who lives on the surface, and who only below it, how they behave, and their pictures. All look to the left."""
    species, deep, pictures, places = [], [], [], {}
    below = lambda c: all(h.startswith("cavern") for h in c.habitats)        # noqa: E731
    for c in sorted(A.FAUNA, key=below):
        (deep if below(c) else species).append(asdict(c) | {"name": called(c.key), "about": about(c.key), "title": called(c.key).title(), "nature": B.nature_of(c.key), "steeped": c.key in STEEPED,
                                    "speed": MonsterTemplate.from_creature(c).speed} | asdict(B.behavior_of(c.key)))
        places[c.key] = len(pictures)
        pictures.append(art.creature(c.key, CELL))
    write("fauna.json", {"species": species, "deep": deep, "aspects": [{"key": a.key, "about": a.about, "tint": a.tint, "level": a.level, "weight": a.weight} for a in ASPECTS]})
    atlas("creatures", pictures, places)
    edges()
    print(len(species), "creatures and", len(deep), "below the ground")


def plain(o) -> dict:
    """A table entry as JSON takes it: dice as text, sets in order."""
    def one(v):
        if isinstance(v, rules.Dice):
            return str(v)
        if isinstance(v, (set, frozenset)):
            return sorted(v)
        if isinstance(v, dict):
            return {k: one(x) for k, x in v.items()}
        return [one(x) for x in v] if isinstance(v, (tuple, list)) else v
    return {f: one(getattr(o, f)) for f in o.__dataclass_fields__}


def fights() -> None:
    """What a fight takes besides the heroes: the kinds of monsters, aspects, commands of leaders, made gear and what the fallen leave."""
    write("fight.json", {
        "kinds": {k: {f: str(v) if isinstance(v, rules.Dice) else v for f, v in row.items()} for k, row in monsters._KIND.items()},
        "size_words": monsters._SIZE_WORDS, "aspects": [plain(a) for a in ASPECTS], "commands": [plain(c) for c in rally.COMMANDS.values()],
        "modes": rules.ATTACK_MODES, "kind_weights": loot.KIND_WEIGHTS, "essence_kinds": sorted(loot._ESSENCE_KINDS),
        "trophies": {species: it.key for species, it in items.TROPHY_OF.items()}, "purses": sorted(PURSES), "purse_kinds": sorted(PURSE_KINDS),
        "bloodlines": [b.key for b in lineage.BLOODLINES], "grades": [plain(g) for g in GRADES], "grade_reach": reagents.REACH, "runes": [plain(r) for r in forge.RUNES],
        "wooden": forge._WOODEN, "mod_names": party.MOD_NAMES, "same": sorted(words._SAME), "maladies": spells.RANDOM_MALADIES,
        "mana_regen": rest.MANA_REGEN})


def veins() -> None:
    """What lies in the ground and how it got there."""
    cfg = WorldConfig()
    rocks = [m for m in M.MATERIALS if m.cls in M.LAYER_CLASSES]
    rates, out = voxel._placement_rates(cfg), []
    for m in M.DEPOSIT_MATERIALS:
        hosts = {r.key: [form, pref] for r in rocks for o, form, pref in voxel._rock_options(r.key) if o is m}
        out.append({"key": m.key, "id": m.id, "hosts": hosts, "replaces": [r.key for r in rocks if any(M.host_matches(o.host, r) for o in m.occurrences)], "rate": rates[m.key],
                    "depth": m.depth, "affinity": m.affinity, "arcane": m.cls == M.ARCANE, "min_flux": m.min_flux, "alignment": m.alignment})
    write("veins.json", {"minerals": out, "lenses": M.SURFACE_LENSES, "placers": [[m, [r.key for r in rocks if M.host_matches(src, r)], w] for m, src, w in M.PLACERS],
                         "ore_of": {k: v for k, v in reagents.ORE_OF.items() if k in M.BY_KEY}, "attempts": 3.0 / cfg.mineral_scarcity, "surface": cfg.surface_resources,
                         "spires": 0.12 / cfg.mineral_scarcity})


def towns() -> None:
    """What inns, shops, temples and masters go by."""
    write("town.json", {
        "shop_kinds": [plain(k) for k in shops.SHOP_KINDS.values()], "shops_by_tier": services.SHOPS_BY_TIER, "rooms_by_tier": services.ROOMS_BY_TIER,
        "ranks": services._RANK_TIER, "rooms": [plain(r) for r in services.ROOMS.values()], "inn_adjectives": services._ADJ, "inn_nouns": services._NOUN,
        "masters": _SPHERES, "spheres": {c.race: c.spheres for c in CULTURES}, "people_of": {r.key: reputation.people_of(r.key) for r in RACES},
        "regard": {f"{a}|{b}": n for (a, b), n in sorted(reputation.BLOOD.items())},
        "echo": {p: [[b, n] for (a, b), n in reputation.ECHO.items() if a == p] for p in reputation.PEOPLES}, "people_names": reputation.PEOPLES,
        "factions": [plain(f) for f in factions.FACTIONS], "faction_ranks": factions.RANKS})


def heroes() -> None:
    """The rules of the heroes: peoples, classes, skills, the Dao, spells and gear, and a picture for every kind of hero."""
    rows = lambda many: [plain(o) for o in many]                 # noqa: E731
    write("rpg.json", {
        "rules": plain(rules.DEFAULT_RULES),
        "human": dict(rpg.starting_attributes("human")),
        "peoples": [plain(p) | {"name": folk_name(p.key)} for p in lineage.PEOPLE.values()],
        "bloods": [plain(b) | {"opposed": b.opposed, "line": b.is_bloodline} for b in lineage.BLOOD_BY_KEY.values()],
        "techniques": rows(lineage.TECHNIQUES), "default_technique": lineage.DEFAULT_TECHNIQUE,
        "essences": [g.essence for g in GRADES[lineage.ESSENCE_GRADE - 1:]], "steps": lineage.STEPS,
        "classes": [plain(c) | {"learns": [s.key for s in skills.SKILLS if c.may_learn(s.key)]} for c in classes.CLASSES],
        "talents": classes.CRAFT_TALENTS,
        "skills": rows(skills.SKILLS), "tiers": rows(tiers.TIERS), "stealth_start": tiers.STEALTH_START,
        "legends": legends.LEGENDS, "branches": rows(branches.BRANCHES),
        "elements": rows(dao.ELEMENTS), "paths": rows(dao.PATHS), "higher": rows(dao.HIGHER_DAOS),
        "spells": [plain(s) | {"family": s.family, "about": s.describe()} for s in spells.SPELLS], "books": spells.SPELLBOOKS,
        "first_spells": character._FIRST_SPELLS, "exploring_spells": character._EXPLORING_SPELLS,
        "kit": items.STARTING_KIT, "stacks": items.STARTING_STACKS, "armor_users": {k: sorted(v) for k, v in items.ARMOR_USERS.items()},
        "shield_users": sorted(items.SHIELD_USERS), "party": party.DEFAULT_PARTY})
    write("items.json", [plain(i) | {"stackable": i.stackable, "magical": i.magical, "about": party.describe_item(i), "sort": bags.sort_of(i), "family": FAMILY_OF.get(i.key, ""), "stack": bags.stack_of(i),
                                     "each": bags.slots_each(i)} for i in items.ITEMS])
    looks = ["human", "dwarf", "elf", "half_dwarf", "half_elf"] + [f"{p}:{b.key}" for p in ("yao", "half_yao") for b in lineage.BLOODLINES]
    (OUT / "art/heroes").mkdir(parents=True, exist_ok=True)
    for who in looks:                                            # a sheet for each people: classes across, women above men
        sheet = pygame.Surface((len(classes.CLASSES) * CELL, 2 * CELL), pygame.SRCALPHA)
        for i, c in enumerate(classes.CLASSES):
            for j, sex in enumerate(("female", "male")):
                sheet.blit(art.figure((who, sex, c.key), CELL), (i * CELL, j * CELL))
        pygame.image.save(sheet, str(OUT / "art/heroes" / f"{who.replace(':', '_')}.png"))
    print(len(looks), "peoples of heroes")


def fates() -> None:
    """What fate rolls a hero from, the gifts it brings, and the spirit beasts among them."""
    shapes = range(1, len(treasures.GROWTH) + 1)
    keys = [f"fate_{w}_{e.key}_{n}" for w in treasures.WEAPONS for e in dao.ELEMENTS for n in shapes] + [f"fate_pearl_{e.key}_{n}" for e in dao.ELEMENTS for n in shapes] \
        + [f"fate_ring_{n}" for n in shapes] + [f"fate_blood_{b.key}" for b in lineage.BLOODLINES]
    looks = {k: [[s, ""] if isinstance(s, str) else s for s in ages] for k, ages in art.SPIRIT_BEASTS.items()}
    looks["tortoise"][2] = ["desert_tortoise", ""]
    write("fate.json", {
        "people_weight": fate.PEOPLE_WEIGHT, "rare_bloods": fate.RARE_BLOODS, "gifts": fate.GIFTS, "human_blood": fate.HUMAN_BLOOD, "gift_words": fate.GIFT_WORDS,
        "growth": treasures.GROWTH, "fate_weapons": list(treasures.WEAPONS), "least": fate.LEAST, "most": fate.MOST,
        "fated": [plain(i) | {"stackable": i.stackable, "about": party.describe_item(i), "sort": bags.sort_of(i), "family": FAMILY_OF.get(i.key, ""), "stack": bags.stack_of(i), "each": bags.slots_each(i)}
                  for i in map(items.ITEM_BY_KEY.__getitem__, keys)],
        "beasts": [plain(k) | {"element": k.element, "gentle": k.gentle, "looks": looks[k.key], "class": plain(beasts._CLASS[k.key]) | {"learns": []}} for k in beasts.SPIRIT_BEASTS],
        "arts": [plain(a) for a in beasts.ARTS], "curves": {"hide": beasts.HIDE, "aim": beasts.AIM, "might": beasts.MIGHT}, "gentle": beasts.GENTLE, "blows": beasts.BLOWS,
        "art_levels": beasts.ART_LEVELS, "core_pieces": beasts.CORE_PIECES, "core": beasts.CORE, "ages": beasts.AGES})


def dungeons() -> None:
    """Who and what waits in the dungeons, and how their walls look."""
    (OUT / "art/dungeon").mkdir(exist_ok=True)
    looks = {}
    for key, (wall, floor, ceiling, light) in crawl.LOOKS.items():
        looks[key] = {"light": light, "wall": wall[0], "floor": floor[0]}
        for part, (colour, style) in (("wall", wall), ("floor", floor), ("ceiling", ceiling)):
            pygame.image.save(pygame.surfarray.make_surface(ink.fabric(colour, style)), str(OUT / "art/dungeon" / f"{key}_{part}.jpg"))
        stone = tuple(int(0.4 * a + 0.6 * b) for a, b in zip(wall[0], (170, 166, 160)))
        pygame.image.save(pygame.surfarray.make_surface(ink.fabric(stone, "masonry")), str(OUT / "art/dungeon" / f"{key}_stair.jpg"))
        for name, tile in (("door", "+"), ("locked", "L"), ("secret", "S")):
            pygame.image.save(pygame.surfarray.make_surface(ink.door(ink.fabric(*wall), tile)), str(OUT / "art/dungeon" / f"{key}_{name}.jpg"))
    write("dungeon.json", {
        "themes": [plain(t) for t in themes.THEMES.values()], "looks": looks, "floor_traps": gen.FLOOR_TRAPS, "chest_traps": gen.CHEST_TRAPS,
        "fountains": gen.FOUNTAINS, "epithets": gen._EPITHETS, "bands": BANDS, "spirits": SPIRITS,
        "nodes": gather.NODE_KINDS, "skills": delve.SKILL_OF})


def cave_ground() -> None:
    """A cave as a place to fight in: washes of rock one behind the other, with stone hanging from the roof and growing from the floor."""
    (OUT / "art/grounds").mkdir(exist_ok=True)
    w, h, horizon = 1280, 500, 180
    rng = np.random.default_rng(24)
    grain = brush.over(4, w, h) * 0.6 + brush.over(16, w, h, 50, 9) * 0.4                # columns, rows
    x, y = np.arange(w), np.arange(h)[None, :]
    shade = 0.30 + 0.10 * (grain - 0.5)
    light = np.exp(-(((x[:, None] - 640) / 430.0) ** 2)) * np.exp(-(((y - 390) / 190.0) ** 2))       # of the torch
    floor = 1 / (1 + np.exp(-(y - horizon - 8) / 6.0))
    shade = shade * (1 - floor) + floor * (0.46 + 0.34 * light + 0.16 * (grain - 0.5))
    for k, (count, long, wide, dark) in enumerate([(46, 60, 16, 0.24), (26, 100, 26, 0.17), (13, 160, 42, 0.10)]):
        top = 22 + 14 * k + 9 * np.sin(x / (90.0 - 20 * k) + k) + 5 * np.sin(x / 23.0 + 2 * k)
        for c in rng.uniform(0, w, count):
            size = rng.uniform(0.4, 1.0)
            near = np.clip(1 - np.abs(x - c) / (wide * size), 0, 1)
            top = np.maximum(top, 18 + long * size * near ** 1.7)
        middle = np.abs(x - w / 2) / (w / 2)
        top = top * (0.65 + 0.6 * middle ** 2)
        over = 1 / (1 + np.exp((y - top[:, None]) / 1.1))
        edge = np.exp(-((y - top[:, None]) / 1.8) ** 2)
        shade = shade * (1 - over) + over * (dark + 0.10 * grain)
        shade = shade * (1 - 0.6 * edge)
    for c in list(rng.uniform(0, 380, 9)) + list(rng.uniform(900, w, 9)):                    # what grows from the floor, at the sides
        size, base = rng.uniform(0.3, 1.0), horizon + rng.uniform(0, 40)
        near = np.clip(1 - np.abs(x - c) / (30 * size), 0, 1)
        tip = base - 95 * size * near ** 1.7
        inside = (1 / (1 + np.exp((tip[:, None] - y) / 1.1))) * (y < base) * (near > 0)[:, None]
        shade = shade * (1 - inside) + inside * (0.16 + 0.10 * grain + 0.10 * np.clip((x - c) / (30 * size), -1, 1)[:, None] * np.sign(640 - c))
    rgb = np.stack([shade * 1.0 + 0.10 * light * floor, shade * 0.98 + 0.05 * light * floor, shade * 1.06 - 0.03 * light * floor], axis=2)
    ground = pygame.surfarray.make_surface((np.clip(rgb, 0, 1) * 255).astype(np.uint8))
    for _ in range(34):                                                                       # pebbles
        px, py = rng.uniform(0, w), horizon + 20 + 290 * rng.uniform(0, 1) ** 1.3
        r = 2 + 6 * (py - horizon) / 320
        pygame.draw.ellipse(ground, (62, 60, 66), (px, py, r * 2.4, r * 1.4))
        pygame.draw.ellipse(ground, (30, 28, 34), (px, py, r * 2.4, r * 1.4), 1)
    ground.blit(ink.seal(28), (14, 14))
    pygame.image.save(ground, str(OUT / "art/grounds/cave.jpg"))


def main() -> None:
    peoples()
    houses()
    pygame.init()
    pygame.display.set_mode((8, 8))
    art.set_ink(True)
    for part in ("data", "art"):
        (OUT / part).mkdir(parents=True, exist_ok=True)

    grounds = {}
    for m in M.MATERIALS:
        if m.cls in (M.SOIL, M.ORE, M.GEM, M.MINERAL, M.ARCANE) or m.cls in M.LAYER_CLASSES:
            grounds[m.key] = {"soil": m.cls == M.SOIL, "tint": ink.tint(art.colour_of(m.id)), "style": art.style_of(m.id), "rock": m.cls in M.LAYER_CLASSES}
    covers = {name: {"tint": ink.tint(art.colour_of(k)), "style": art.style_of(k)} for name, k in (
        ("water", art.WATER), ("deep", art.DEEP), ("mid", art.MID), ("ice", art.ICE), ("snow", art.SNOW), ("stones", art.STONES),
        ("pool", art.POOL), ("mire", art.MIRE))}
    for name, tint in (("water", (176, 207, 236)), ("mid", (158, 193, 227)), ("deep", (138, 176, 215)), ("shoal", (197, 221, 238)), ("ford", (214, 230, 238))):
        covers[name] = {"tint": tint, "style": "water"}      # a clearer blue than the Python game has: water has to be seen at once
    write("materials.json", {"grounds": grounds, "covers": covers, "marks": {k: list(v) for k, v in ink._MARKS.items()},
                             "rocks": {"sedimentary_continental": M.SEDIMENTARY_CONTINENTAL, "sedimentary_oceanic": M.SEDIMENTARY_OCEANIC,
                                       "extrusive": M.EXTRUSIVE_ROCKS, "metamorphic": M.METAMORPHIC_ROCKS, "intrusive": M.INTRUSIVE_ROCKS}})

    pictures: list[pygame.Surface] = []
    places: dict[str, int] = {}

    def keep(name: str, picture: pygame.Surface) -> None:
        places[name] = len(pictures)
        pictures.append(picture)

    species = []
    for sp in F.FLORA:
        if any(h.startswith("cavern") for h in sp.habitats) and "cavern1" not in sp.habitats:
            continue                                        # of what grows below only what the shallow caves have
        shape, colour = shape_of(sp)
        name = shape if colour is None else f"{shape}_{'%02x%02x%02x' % colour}"
        if f"plant/{name}/0" not in places:
            for seed in range(4):
                keep(f"plant/{name}/{seed}", scrub.plant(shape, CELL, seed) if shape in scrub.PAINTERS else brush.plant(shape, CELL, colour, seed))
        species.append({"key": sp.key, "kind": sp.kind, "tree": sp.kind in F.TREE_KINDS, "habitats": sp.habitats, "weight": sp.weight,
                        "temp": sp.temp, "alignment": sp.alignment, "min_flux": sp.min_flux, "picture": name,
                        "gives": gather.material_of(sp.key) or "", "food": supplies.edible(sp.key)})
    write("flora.json", species)
    write("scrub.json", scrub.rows())
    for name in dict.fromkeys(row[1] for row in scrub.SCRUB):
        for seed in range(4):
            keep(f"plant/{name}/{seed}", scrub.plant(name, CELL, seed))
    write("water_plants.json", water_plants.rows())
    for name in water_plants.PAINTERS:
        for seed in range(4):
            keep(f"plant/{name}/{seed}", water_plants.plant(name, CELL, seed))
    for kind in MARK_KINDS:
        for k in range(6):
            keep(f"mark/{kind}/{k}", ink._mark(kind, CELL, k))
    keep("shadow", art.fit(art.shadow(96), CELL))
    stair = pygame.Surface((CELL, CELL), pygame.SRCALPHA)
    ink.stair(stair, stair.get_rect(), True, (0, -1), True)
    keep("stair", stair)
    for name in ("chest", "chest_open", "fountain", "fountain_dry", "portal", "trap"):
        keep(f"thing/{name}", art.sprite(f"thing/{name}", CELL))
    for name in gather.NODE_KINDS:
        keep(f"thing/{name}", art.sprite(f"item/node_{name}", CELL))
    for role in art.SIGNS:
        keep(f"sign/{role}", art.sign(role, CELL))
    for name, (kind, rank, ruined) in SITES.items():
        keep(f"site/{name}", ink.site_mark(kind, rank, ruined, CELL))

    atlas("ink", pictures, places)
    creatures()
    heroes()
    fights()
    fates()
    towns()
    veins()
    dungeons()
    cave_ground()

    # four grains of the paper in one repeating picture: fine, wide, blotches, and the evenly spread patches of snow and pools
    grain = np.stack([brush.noise(3), brush.noise(12), brush.noise(40)], -1)
    pygame.image.save(pygame.surfarray.make_surface((np.clip(grain, 0, 1) * 255).astype(np.uint8)), str(OUT / "art" / "grain.png"))
    pygame.image.save(ink.paper((1024, 1024)), str(OUT / "art" / "paper.jpg"))
    icon = ink.paper((1024, 1024)).copy()                 # the sign of the app: a pine on a hill
    tree = pygame.transform.smoothscale(brush.plant("pine", 384, None, 1), (860, 860))
    icon.blit(tree, (82, 60))
    for size, name in ((1024, "icon"), (180, "icon180"), (144, "icon144"), (512, "icon512")):
        pygame.image.save(pygame.transform.smoothscale(icon, (size, size)), str(OUT / "art" / f"{name}.png"))
    drift = (art.drifts(48) * 255).astype(np.uint8)
    pygame.image.save(pygame.surfarray.make_surface(np.repeat(drift[..., None], 3, 2)), str(OUT / "art" / "drifts.png"))
    print(len(pictures), "pictures,", len(species), "plants,", len(grounds), "grounds")


if __name__ == "__main__":
    main()
