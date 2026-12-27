"""Characters and combat after Wizardry VI/VII (logic only, no rendering).

    from worldgen.rpg import create_party, Encounter, SAMPLE_MONSTERS, Attack, Cast

    party = create_party([("Brenna", "dwarf", "fighter"), ("Sil", "elf", "mage")], seed=7)
    wolves = SAMPLE_MONSTERS["wolf"].spawn_group(party_rng, 3)
    fight = Encounter(party, [wolves], seed=1)
    fight.round({party.members[1]: Cast("sleep", 1, 0)})
    result = fight.run()
"""
from .beasts import (AGES, ARTS, ART_BY_KEY, BEAST_BY_KEY, CORE_PIECES, KIND_OF, SPIRIT_BEAST, SPIRIT_BEASTS, BeastKind,
                     SpiritBeast, beast_name, core_food, heroes, random_kind, spirit_beast, tame_kind, taming_chance)
from .branches import BRANCH_BY_KEY, BRANCHES, Branch
from .character import (POUCH_BEASTS, Character, LevelUp, Party, create_character, create_party, eligible_classes,
                        points_needed, roll_bonus_points, starting_attributes)
from .classes import CLASS_BY_KEY, CLASSES, CharacterClass
from .combat import (Attack, Breathe, Cast, Defend, Dispel, Encounter, Equip, Flee, Hide, Rally, Result, Tame, UseItem,
                     encounter_from_creatures)
from .crafts import (CRAFTS, RECIPES, Recipe, Target, Work, best_crafter, changed, craft, find_target, hire, materials, outlook, recipe,
                     recipes, salvage, salvage_of, targets)
from .cultivation import realm_title
from .dao import CHANGE_PRICE, ELEMENT_BY_KEY, ELEMENTS, HIGHER_BY_PAIR, HIGHER_DAOS, PATH_BY_KEY, PATHS, Element, HigherDao, Path
from .fate import Fate, Gift, roll_fate
from .items import ITEM_BY_KEY, ITEMS, KINDS, Item, items_of
from .legends import LEGENDS
from .lineage import ANCESTRIES, BLINDNESS, BLOOD_BY_KEY, BLOODLINES, PEOPLE, STEPS, TECHNIQUE_BY_KEY, TECHNIQUES, blood_attributes, stage_words
from .loot import Loot, hand_out, hand_over, random_item, roll_loot, stack_name, treasure_chest
from .magic import Event, cast, cast_outside_combat, use_item, use_item_outside_combat
from .monsters import SAMPLE_MONSTERS, Monster, MonsterTemplate
from .races import PLAYABLE, PROFILE_BY_KEY, RaceProfile
from .rules import ATTRIBUTES, DEFAULT_RULES, REALMS, Dice, Rules
from .skills import CRAFT_SKILLS, SKILL_BY_KEY, SKILLS, Skill
from .spells import BOOK_NAMES, SPELL_BY_KEY, SPELLS, Spell
from .tiers import BASIC, DIVINE, EXPERT, GRANDMASTER, LEGENDARY, MASTER, TIERS, Tier

__all__ = [n for n in dir() if not n.startswith("_")]
