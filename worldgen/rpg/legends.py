"""Legendary and Divine: what the two tiers above Grandmaster let a skill do.

Only skills on a character's path get there, and only skills listed here: the others have no rule in the game
yet that a legend could stretch. ``Character.legend(skill)`` is 0, 1 (Legendary) or 2 (Divine); the effects are
read where the skill applies (``combat``, ``magic``, ``character``, ``dungeon.delve``).
"""
from __future__ import annotations

_WEAPON = ("every attack gets one more swing", "blows never glance off")
_BOOK = ("its spells are 15 % harder to resist", "its damage and healing are two fifths stronger")
_FINDER = ("15 % better chances in dungeons", "chances in dungeons never fall below 90 %")

LEGENDS: dict[str, tuple[str, str]] = {
    **{k: _WEAPON for k in ("sword", "axe", "mace_flail", "wand_dagger", "pole_staff", "throwing", "sling", "bow",
                            "hands_feet", "firearms")},
    **{k: _BOOK for k in ("thaumaturgy", "theology", "alchemy", "theosophy")},
    **{k: _FINDER for k in ("scouting", "skulduggery")},
    "shield": ("armour class 2 better behind a shield", "armour class 4 better behind a shield"),
    "reflexion": ("armour class 2 better", "armour class 4 better"),
    "power_strike": ("three blows in four land with full force", "every blow lands with full force"),
    "snake_speed": ("acts far earlier in the round", "acts before almost everyone"),
    "eagle_eye": ("ranged attacks hit 10 % more often", "every fourth shot does double damage"),
    "mind_control": ("mental resistance 25 % higher", "never sleeps, fears, or loses their mind to a foe"),
    "ninjutsu": ("leads the party into an ambush: a round before the foes can act",
                 "half of the time a strike out of hiding leaves them hidden"),
    "kirijutsu": ("killing blows work on the undead, constructs and others that are immune",
                  "a boss below a quarter of its hit points dies of a killing blow"),
    "oratory": ("never misspeaks a spell", "casts even when silenced"),
    "music": ("never plays a sour note", "instruments work two power levels higher"),
    "scribe": ("never misreads a scroll", "scrolls work two power levels higher"),
    "artifacts": ("wands never crumble", "wands work two power levels higher"),
}

FULL_FORCE = (0, 75, 100)           # Power Strike: percent of blows with the highest damage
FIRST_STRIKE = (0, 5, 15)           # Snake Speed: initiative
FINDER_BONUS, FINDER_FLOOR = 15, 90
RESIST_LESS = 15
BOOK_POWER = 1.4
ITEM_POWER = 2
STAY_HIDDEN = 50                    # Divine Ninjutsu, and the Dao of Night
MERCY_SHARE = 0.25                  # a boss below this share of its hit points can be killed outright
