"""Life between the fights: time of day, resting, inns and shops (logic only, no rendering).

    from worldgen.play import GameClock, ServiceBook, camp

    clock = GameClock()                       # day 1, 08:00
    book = ServiceBook(world, clock)          # inns and shops of every settlement, with their stock
    town = book.at(settlement)                # Services: .inn, .shops, .temple
    town.shop("alchemist").buy(party, party.members[0], "heal_potion")
    night = town.inn.stay(party, clock, "room")           # safe, sleeps until morning
    night = camp(party, clock, world=world, tile=(tx, ty), danger=3)   # outside: may be ambushed
    supplies.portions(party), supplies.nights(party)       # what sleeping outside uses up, see supplies.py
    gather.mine(...), gather.pick(...)        # ore and herbs for the crafts, see gather.py
    if night.ambush:
        fight = night.encounter(party)

    frontier = Frontier(world, sim, clock)    # the cells of the game: calculated when the party gets there
    frontier.start(gx, gy)
    crossing = frontier.move(gx, gy)          # after every step; a Crossing when the party enters another cell
    stones = Waystones(world, clock, frontier)                   # where the game is saved, and a way to travel
    keeps = Strongholds(world, clock)         # the garrisons in the worst land: pledge, assaults, standing
    guards = Guards(world, clock, keeps)      # who meets the monsters that follow the party into a town, and its reputation there
    rep = Reputation(world, clock, guards, lambda: party.members)      # what peoples, towns, sects and organizations think of it
    journey = Journey(world, party, clock, plan_route(world, tile, goal), frontier)   # days on the road, see travel.py
    stop = journey.go()                       # "encounter": fight, then go() again; "arrived": stop.tile
"""
from . import gather, supplies
from .clock import DAWN, DAY, DUSK, NIGHT, PHASES, GameClock
from .explore import EXPLORE_RULES, CellRecord, Crossing, ExploreRules, Frontier
from .guards import GUARD_RULES, Clash, GuardRules, Guards
from .piles import Piles
from .reputation import REPUTATION_RULES, Reputation, ReputationRules, halls, people_of
from .rest import MANA_REGEN, REST_RULES, Ambush, RestResult, RestRules, ailing, ailment_text, ambush_chance, camp, fade_poison, mana_regen, sleep
from .services import CITY_ROOMS, ROOMS, Inn, Room, ServiceBook, Services, services_for, settlement_tier
from .strongholds import STRONGHOLD_RULES, StrongholdRules, Strongholds
from .shops import (SHOP_KINDS, Receipt, Shop, ShopError, ShopKind, hand_gold, pay, pool_gold, share_gold, shop_kind_of,
                    total_gold)
from .temple import TEMPLE_RULES, Defeat, Temple, TempleRules, defeat
from .trainers import School, teachers_of, trainers
from .travel import TRAVEL_RULES, Journey, Route, Stop, TravelError, TravelRules, plan_route
from .waystones import WAYSTONE_RULES, Leap, Waystone, WaystoneRules, Waystones

__all__ = [n for n in dir() if not n.startswith("_")]
