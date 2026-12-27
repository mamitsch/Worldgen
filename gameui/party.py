"""The party as the UI shows it.

The rules live in ``worldgen.rpg``. The sheets only read the plain objects below, which
``view`` fills from ``Character.sheet()``; nothing in here rolls dice.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from worldgen import rpg
from worldgen.data.lore import OLDER_FOLK, folk
from worldgen.rpg import bags

ATTRIBUTE_NAMES = {"str": "Strength", "int": "Intelligence", "pie": "Piety", "vit": "Vitality", "dex": "Dexterity",
                   "spd": "Speed", "per": "Personality", "kar": "Karma"}
ATTRIBUTES = tuple(ATTRIBUTE_NAMES[k] for k in rpg.ATTRIBUTES)
REALMS = tuple(r.capitalize() for r in rpg.REALMS)
SKILL_CATEGORIES = ("Weaponry", "Physical", "Academic", "Personal", "Craft")
EQUIP_SLOTS = ("Weapon", "Offhand", "Head", "Torso", "Legs", "Hands", "Feet", "Cloak", "Accessory", "Accessory2")
DEFAULT_PARTY = [("Thorgrim", "dwarf", "fighter"), ("Sylwen", "elf", "ranger"), ("Skrit", "half_yao:fox", "thief"),
                 ("Oomra", "yao:crow", "psionic"), ("Lirael", "half_elf", "mage"), ("Aldous", "human", "priest")]


MOD_NAMES = {"spell_power": "spell damage and healing in percent"}


def nice(key: str) -> str:
    return key.replace("_", " ")


@dataclass
class Item:
    name: str
    kind: str                       # weapon | armor | shield | potion | scroll | instrument | plant
    slot: str = ""                  # where it is worn, empty if it cannot be
    qty: int = 1
    weight: float = 1.0
    equipped: bool = False
    description: str = ""
    key: str = ""                   # key of the rules item; empty for things the rules do not know (gathered plants)
    usable: bool = False            # can be drunk, read, thrown or waved
    can_use: bool = True            # this character may wear or wield it
    loaded: bool = False            # the ammunition the weapon in hand shoots
    cursed: bool = False
    magical: bool = False
    value: int = 0                  # gold for one piece
    parts: tuple = ()               # of the row that stands for all crafting materials: (key, name, count) of each


# the groups of the pack, in display order: heading, kinds
GROUPS = (("Pouches", ("bag",)), ("Weapons and ammunition", ("weapon", "ammo")), ("Armour", ("armor", "shield")), ("Jewellery", ("accessory",)),
          ("Pills, talismans and tools", ("potion", "bomb", "scroll", "wand", "instrument", "treasure")), ("Supplies and light", ("supply", "light", "plant")),
          ("Trophies and materials", ("trophy", "material")))


def group_of(it: "Item") -> int:
    """Place of a thing's group in ``GROUPS``; what belongs to none comes last."""
    return next((i for i, (_, kinds) in enumerate(GROUPS) if it.kind in kinds), len(GROUPS))


@dataclass
class Spell:
    name: str
    realm: str
    level: int
    cost: int                       # spell points per power level
    description: str = ""
    key: str = ""
    max_power: int = 1
    target: str = ""


@dataclass
class Skill:
    name: str
    category: str
    value: int
    key: str = ""
    trainable: bool = False
    tier: str = "Basic"
    cap: int = 100              # the open tier allows no more
    by_study: bool = False      # grows with skill points, not only by use
    next_tier: str | None = None
    next_price: int = 0
    obstacle: str | None = None     # what keeps the next tier shut; None: it can be opened now
    branch: str | None = None       # the chosen version of the skill
    branch_options: tuple = ()      # versions still to choose from: {"key", "name", "text"}

    @property
    def studied(self) -> bool:
        return self.by_study and self.value < self.cap


@dataclass
class Character:
    name: str
    race: str
    profession: str
    level: int
    hp: int
    hp_max: int
    stamina: int
    stamina_max: int
    xp: int = 0
    xp_next: int = 1000
    armor_class: int = 10
    gold: int = 0
    load: float = 0.0
    capacity: float = 0.0
    attributes: dict[str, int] = field(default_factory=dict)
    spell_points: dict[str, list[int]] = field(default_factory=dict)   # realm -> [current, maximum]
    skills: list[Skill] = field(default_factory=list)
    spells: list[Spell] = field(default_factory=list)
    inventory: list[Item] = field(default_factory=list)
    equipment: dict[str, str] = field(default_factory=dict)            # slot -> item name
    conditions: list[str] = field(default_factory=list)
    attacks: list[str] = field(default_factory=list)
    ammo: str = ""                  # what the weapon in hand shoots and how much is left; empty for melee
    skill_points: int = 0
    spell_picks: int = 0
    can_level_up: bool = False
    roots: tuple = ()               # names of the strong root ("" for humans) and the weak ones
    element: str | None = None      # the elementary Dao
    path: str | None = None
    element_waits: bool = False     # may be chosen now, on the level-up screen
    path_waits: bool = False        # may be chosen now, in a temple
    higher_dao: str | None = None   # what element and path have become
    higher_hint: str = ""           # what they can become, or what it does once it is there
    look: tuple = ()                # keys of race, sex and profession, for the picture
    space: dict = field(default_factory=dict)       # slots of the pack: used, slots, bags, special
    closed: tuple = ()              # elements the blood closes
    body: tuple = ()                # (what, words) on ancestry or bloodline, body techniques and sight
    body_short: str = ""            # the same in a few words
    body_options: tuple = ()        # what the next step of the body can be: {"key", "name", "text"}
    body_level: int = 0             # level and price of that step
    body_price: int = 0
    beast: str = ""                 # what kind of spirit beast this is, in a sentence; empty for heroes
    master: str = ""
    art_points: int = 0             # of a spirit beast, to be spent on ``arts``: (name, depth, what it does)
    arts: tuple = ()
    core: tuple = (0, "", "")       # grade, what it gives, what it asks for
    body_obstacle: str | None = "no step left"      # what keeps it shut; None: it can be taken now

    @property
    def alive(self) -> bool:
        return self.hp > 0

    @property
    def owes_choices(self) -> bool:
        """A level is waiting, a new skill tier can be opened or a spell chosen."""
        return self.alive and (self.can_level_up or self.art_points > 0 or self.spell_picks > 0 or self.element_waits or self.body_obstacle is None
                               or any(s.trainable and (s.obstacle is None or s.branch_options) for s in self.skills))

    @property
    def has_choices(self) -> bool:
        """Like ``owes_choices``, but also when points are only being saved."""
        return self.owes_choices or (self.alive and self.skill_points > 0)


def view(ch: "rpg.Character", extra: list[Item] | None = None, party=None) -> Character:
    """What the sheets show of one rules character. ``extra``: party things the rules do not track.
    ``party``: all members, whose packs may hold what the next step of the body needs."""
    s = ch.sheet()
    stuff = [i for i in s["inventory"] if i["kind"] == "material"]             # one row for all of them
    worn = {k.capitalize(): rpg.ITEM_BY_KEY[v].name for k, v in s["equipment"].items() if v}
    items = [Item(i["name"], i["kind"], (i["slot"] or "").capitalize(), i.get("count", 1), i["weight"], i["equipped"],
                  describe_item(rpg.ITEM_BY_KEY[i["key"]]), i["key"], i.get("usable", False), i.get("can_use", True),
                  i.get("loaded", False), i.get("cursed", False), i.get("magical", False), i.get("value", 0))
             for i in s["inventory"] if i["kind"] != "material"]
    if stuff:
        n = sum(i["count"] for i in stuff)
        items.append(Item("Crafting materials", "material", "", n, sum(i["count"] * i["weight"] for i in stuff) / n,
                          parts=tuple((i["key"], i["name"], i["count"]) for i in sorted(stuff, key=lambda i: -i["count"])),
                          description=", ".join(f"{i['name']} {i['count']}" for i in sorted(stuff, key=lambda i: i["name"])) + "."))
    shot = s.get("ammo")
    stacked: dict = {}
    for it in items:                                     # two potions of a kind are one row with a count
        same = stacked.get((it.key, it.equipped))
        if same is None:
            stacked[it.key, it.equipped] = it
        else:
            same.qty += it.qty
    items = list(stacked.values())
    for it in items:
        it.loaded = it.loaded or bool(shot and it.kind == "ammo" and it.key == shot["key"])
    h = s["higher_dao"]
    ammo = "" if not shot else f"{shot['name']} x{shot['count']}" if shot["name"] else "no ammunition"
    out = Character(
        s["name"], OLDER_FOLK.get(s["race"], folk(s["race"])).title(), s["class_name"], s["level"], s["hp"], s["hp_max"], s["stamina"],
        s["stamina_max"], s["xp"], s["xp_next"], s["armor_class"], s["gold"], s["load"], s["carrying_capacity"],
        {ATTRIBUTE_NAMES[k]: v for k, v in s["attributes"].items()},
        {k.capitalize(): list(v) for k, v in s["spell_points"].items()},
        [Skill(k["name"], k["category"].capitalize(), k["value"], k["key"], ch.may_learn(k["key"]),
               k["tier"], k["cap"], k["by_study"], k["next_tier"], k["next_price"], k["obstacle"],
               k["branch"], tuple(k["branch_options"])) for k in s["skills"]],
        [Spell(p["name"], p["realm"].capitalize(), p["level"], p["cost"], p["description"], p["key"], p["max_power"],
               p["target"]) for p in sorted(s["spells"], key=lambda p: REALMS.index(p["realm"].capitalize()))],
        sorted(items + list(extra or []), key=lambda it: (group_of(it), not it.equipped)), worn, [nice(c) for c in s["conditions"]],
        [f"{a['name']} {a['damage']}, {a['to_hit']}% to hit" + (f", {a['attacks']} attacks" if a["attacks"] > 1 else "")
         for a in s["attacks"]],
        ammo, s["skill_points"], s["spell_picks"], s["can_level_up"], tuple(s["roots"]), s["element"], s["path"],
        s["element_waits"], s["path_waits"], h["name"] if h and h["open"] else None,
        "" if not h else f"Dao of {h['name']}: {h['text']}" + ("." if h["open"] else ", once a skill of the path is Legendary."),
        (s["race"], s["sex"], s["class"]), s["space"])
    out.closed, out.body = tuple(s["closed"]), _body_words(s)
    out.body_short = ", ".join(([f"{s['blood']['name']} {s['blood']['stage']}"] if s["blood"] else [])
                               + [f"{t['name']} {t['depth']}" for t in s["techniques"]])
    out.body_options, out.body_price, out.body_level = tuple(s["body_options"]), s["body_price"], s["body_level"]
    out.body_obstacle = ch.body_obstacle(party)
    if ch.is_beast:
        out.race, out.profession, out.look = ch.age.capitalize(), ch.kind.name, (f"beast:{ch.blood}", s["sex"], ch.age)
        out.beast, out.master = ch.kind.text, ch.master
        out.art_points = ch.art_points if ch.open_arts else 0
        out.arts = tuple((rpg.ART_BY_KEY[a].name, depth, ch.art_words(a, depth)) for a, depth in ch.arts.items())
        out.core = (ch.core, ch.core_words(), ch.hunger)
    elif (blood := s["blood"]) and blood["line"]:
        out.look = (f"{s['race']}:{blood['key']}" if s["race"] != "human" else "human", *out.look[1:])
        if s["race"] != "human":
            out.race = blood["name"] + " " + out.race
    return out


SIGHT_WORDS = {"day": "by daylight", "night": "by moonlight too", "dark": "in total darkness too"}


def _body_words(s: dict) -> tuple:
    if not s["blood"] and not s["techniques"]:
        return ()                                       # made before there were bloodlines
    out = []
    if (b := s["blood"]):
        out.append(("Bloodline" if b["line"] else "Ancestry", f"{b['name']}, {b['stage']}: {b['text']}"))
    out += [("Technique", f"{t['name']}, depth {t['depth']}: {t['text']}") for t in s["techniques"]]
    return (*out, ("Sees", SIGHT_WORDS[s["sight"]]))


def describe_item(it) -> str:
    parts = []
    if it.damage is not None and str(it.damage) != "0":
        parts.append(f"Damage {it.damage}" + (f", {it.hands}-handed" if it.hands == 2 else ""))
    if it.to_hit:
        parts.append(f"{it.to_hit:+d}% to hit")
    if it.ac:
        parts.append(f"armor class {-it.ac:+d}")
    if it.bonus:
        parts.append(f"enchanted {it.bonus:+d}")
    if it.kind == "ammo":
        parts.append(f"{it.ammo} for a launcher of that kind")
    elif it.ammo:
        parts.append(f"shoots {it.ammo}s")
    for what, n in it.mods:
        parts.append(f"{MOD_NAMES[what]} {n:+d} while worn" if what in MOD_NAMES else f"{nice(what)} {n:+d} while worn")
    if it.spell:
        parts.append(f"releases {rpg.SPELL_BY_KEY[it.spell].name} at power {it.power}")
    if it.effect == "mana":
        parts.append(f"restores {4 * it.power} spell points in every realm")
    if it.kind == "treasure" or it.fated and it.kind != "bag":
        parts.append(it.description)
    if it.breaks:
        parts.append("may crumble when used")
    if it.cursed:
        parts.append("cursed: it cannot be taken off")
    if it.kind == "bag":
        parts.append(it.description)
    else:
        each, stack = bags.slots_each(it), bags.stack_of(it)
        if each > 1 or stack > 1:
            parts.append(f"{stack} to a slot" if stack > 1 else f"takes {each} slots")
    if it.value:
        parts.append(f"worth {it.value} gold")
    return (", ".join(parts) or "Nothing special").capitalize() + "."


def default_party(seed: int = 0) -> "rpg.Party":
    return rpg.create_party(DEFAULT_PARTY, seed=seed)
