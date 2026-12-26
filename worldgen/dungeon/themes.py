"""Themes: who lives in a dungeon, from its first floor to its last boss.

    theme = THEMES["magma"]
    theme.roster              # species keys of ``data/fauna.py``, weakest first
    theme_of(world, site)     # which theme the dungeon of a site has

A theme is a list of species that belong together. Each floor takes those whose own level is close to the
level of the floor, so a magma dungeon starts with lizards and ends with magma elementals and their lord.
Which theme a place gets depends on what happened to it and on the land above: magma under volcanic country,
frost under the cold, storms high in the mountains.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from ..core import mix, py_rng
from ..data import fauna as A

# the variants of a boss
TITAN, WARLORD, QUEEN = "titan", "warlord", "queen"


@dataclass(frozen=True)
class Theme:
    key: str
    name: str                       # "insect hive": "Catacombs of X, an insect hive"
    omen: str                       # what the party notices at the entrance
    roster: tuple[str, ...]
    bosses: dict = field(default_factory=lambda: {TITAN: 1, WARLORD: 1, QUEEN: 1})      # variant -> weight
    ruler: str = "caller"           # of a swarm: "X, queen of the giant spiders"
    gifts: tuple[str, ...] = ("fury", "haste", "shelter", "mend")       # commands of a warlord, see ``rpg.rally``
    might: float = 1.0              # of its bosses and their following. The undead and machines shrug off sleep, fear
    #                                 and killing blows, goblins do not: this evens out how hard they are to beat

    @property
    def species(self) -> list:
        return [A.BY_KEY[k] for k in self.roster]


def _t(key, name, omen, roster, titan=1, warlord=1, queen=1, **kw) -> Theme:
    keys = tuple(sorted(roster.split(), key=lambda k: A.BY_KEY[k].level))
    return Theme(key, name, omen, keys, {TITAN: titan, WARLORD: warlord, QUEEN: queen}, **kw)


THEMES = {t.key: t for t in (
    _t("hive", "an insect hive", "The walls are smooth with resin, and something clicks in the dark.",
       "hive_drone giant_roach huge_spider boring_beetle dragon_fly scorpion_man giant_spider hive_soldier "
       "giant_desert_scorpion voracious_cave_crawler acid_beetle giant_cave_spider mantis_stalker hive_guardian "
       "phase_spider hive_champion emperor_scorpion dread_widow hive_tyrant",
       titan=1, warlord=1, queen=4, ruler="queen", might=1.4, gifts=("fury", "haste")),
    _t("crypt", "a crypt of the undead", "Cold air rises, and it smells of old graves.",
       "bone_rat undead_kobold skeleton zombie rotting_corpse shade ghoul grave_mist bogeyman spirit nightstalker "
       "dark_crusader tomb_mummy lifestealer vampire crypt_wraith dragon_zombie death_lord vampire_lord maelific "
       "ancient_lich",
       titan=1, warlord=2, queen=1.5, ruler="summoner", might=0.8, gifts=("shelter", "mend", "fury")),
    _t("warren", "a goblin warren", "Crude totems flank the stair, and drums beat somewhere below.",
       "goblin orc hobgoblin goblin_wolf_rider bugbear hobgoblin_captain cave_troll troll ogre ogre_lord "
       "war_troll giant ettin stone_troll troll_berserker goblin_warlord troll_king",
       titan=1.5, warlord=3, queen=1, ruler="chief", might=1.5, gifts=("fury", "haste", "shelter")),
    _t("dragon", "a brood of dragons", "Shed scales crunch underfoot, and tiny claws scurry away.",
       "kobold kobold_trapper drake_hatchling kobold_dragonguard dragon_puppy draconian wyvern draconian_champion "
       "gas_dragon cave_dragon fire_dragon draconian_overlord dragon elder_wyrm",
       titan=3, warlord=2, queen=1, ruler="broodmother", might=0.75, gifts=("fury", "shelter")),
    _t("magma", "a magma cavern", "Heat shimmers above the stair, and the stone glows red below.",
       "ember_beetle magma_lizard fire_salamander fire_imp magma_crab magma_basilisk fire_man fire_elemental magma_man "
       "hell_hound magma_elemental fire_giant lava_lord fire_dragon phoenix magma_colossus",
       titan=2, warlord=1.5, queen=1, ruler="heart", might=1.1, gifts=("fury", "haste", "mend")),
    _t("frost", "a frozen deep", "Rime covers the steps, and every breath hangs in the air.",
       "frost_mite ice_lizard frost_sprite ice_wolf blizzard_man yeti ice_basilisk frost_elemental ice_golem "
       "frost_giant frost_wraith frost_wyrm glacier_colossus",
       titan=2, warlord=1.5, queen=1, ruler="heart", gifts=("shelter", "mend", "haste")),
    _t("stone", "a living quarry", "The rubble at the stair shifts when nobody looks at it.",
       "pebble_crawler stone_lizard clay_man gabbro_man amethyst_man gargoyle stone_basilisk golem "
       "earth_elemental juggernaut earth_giant crystal_golem stone_colossus",
       titan=3, warlord=1.5, queen=0.7, ruler="heart", might=0.85, gifts=("shelter", "mend")),
    _t("storm", "a howling deep", "The wind blows out of the stair, and your hair stands on end.",
       "spark_wisp gas_cloud thunder_bat storm_hawk storm_harpy lightning_lizard wind_elemental will_o_wisp thunder_basilisk "
       "storm_elemental storm_giant roc storm_dragon tempest_lord",
       titan=2, warlord=1, queen=1.5, ruler="eye", might=1.1, gifts=("haste", "fury")),
    _t("vault", "a vault of puppets", "Far below, metal turns against metal, steady as a heart.",
       "clockwork_beetle clay_man brass_hound defender savant_guard iron_man golem savant_trooper savant_henchman "
       "juggernaut brass_sentinel war_engine bronze_colossus",
       titan=3, warlord=2, queen=0.7, ruler="maker", might=0.8, gifts=("shelter", "mend", "haste")),
    _t("rift", "a broken demon seal", "The air tastes of ash, and the shadows lean the wrong way.",
       "hell_leech ash_fiend fire_imp hungry_head creeping_eye blood_man horned_fiend hell_hound lesser_devil lesser_demon "
       "pit_fiend greater_demon flack demon_prince",
       titan=2, warlord=2, queen=1, ruler="gate", might=1.2, gifts=("fury", "haste")),
    _t("den", "a den of outlaws", "Boot prints lead in, and someone has swept the stair.",
       "bushwacker rogue rodent_man highwayman cutthroat wererat renegade_soldier master_thief blackguard "
       "assassin_adept fallen_knight outlaw_marshal bandit_lord",
       titan=1, warlord=4, queen=0.5, ruler="captain", might=1.6, gifts=("fury", "haste", "shelter", "mend")),
    _t("lair", "a beast lair", "Gnawed bones lie before the stair.",
       "giant_rat crundle troglodyte cave_floater manera vorpal_bunny molemarian strangler draltha green_devourer "
       "blind_cave_bear gaze_hound jabberer swallower werewolf griffon weretiger blind_cave_ogre chimera gorgon minotaur "
       "cyclops poison_giant flack hydra forgotten_beast",
       titan=2, warlord=1, queen=1.5, ruler="mother", might=1.4, gifts=("fury", "haste")),
)}


def _weights(world, site) -> dict[str, float]:
    """How well each theme fits a site: its story first, then the land above."""
    if site.kind == "precursor_vault" or site.style == "vault":
        w = {"vault": 5.0, "stone": 1.0, "storm": 0.7}
    elif site.ruin_cause in ("plague", "famine", "razed"):
        w = {"crypt": 5.0, "hive": 1.0, "warren": 1.0, "lair": 0.5}
    elif site.ruin_cause in ("arcane_surge", "cataclysm"):
        w = {"rift": 4.0, "magma": 1.0, "frost": 0.5, "storm": 1.0, "stone": 0.7}
    elif site.kind == "lair":
        w = {"lair": 2.0, "dragon": 1.5, "hive": 1.5, "warren": 1.5, "rift": 1.0, "crypt": 0.7, "stone": 0.7}
    elif site.ruined is not None:
        w = {"den": 2.0, "warren": 2.0, "lair": 1.5, "dragon": 1.2, "hive": 1.2, "crypt": 0.7}
    else:                                                   # catacombs under the living
        w = {"crypt": 2.5, "hive": 1.5, "warren": 1.5, "den": 1.0, "dragon": 1.0, "lair": 0.7}
    f, at = world.fields, (site.y, site.x)
    heat, volcanism, height = float(f["temperature"][at]), float(f["volcanism"][at]), float(f["elevation"][at])
    if volcanism > 40:
        w["magma"] = w.get("magma", 0.0) + 3.0
        w["dragon"] = w.get("dragon", 0.0) + 0.5
    if heat < 0:
        w["frost"] = w.get("frost", 0.0) + 3.0
    if height > 1500:
        w["storm"] = w.get("storm", 0.0) + 1.0
        w["stone"] = w.get("stone", 0.0) + 1.5
    if heat > 20:
        w["hive"] = w.get("hive", 0.0) + 1.0
    return w


def theme_of(world, site) -> str:
    w = _weights(world, site)
    return py_rng(mix(world.config.seed, "dungeon-theme", site.id)).choices(list(w), list(w.values()))[0]
