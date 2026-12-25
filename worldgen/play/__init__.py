"""Life between the fights: time of day, resting, inns and shops (logic only, no rendering).

    from worldgen.play import GameClock, ServiceBook, camp

    clock = GameClock()                       # day 1, 08:00
    book = ServiceBook(world, clock)          # inns and shops of every settlement, with their stock
    town = book.at(settlement)                # Services: .inn, .shops, .portal
    town.shop("alchemist").buy(party, party.members[0], "heal_potion")
    night = town.inn.stay(party, clock, "room")           # safe, sleeps until morning
    night = camp(party, clock, world=world, tile=(tx, ty), danger=3)   # outside: may be ambushed
    if night.ambush:
        fight = night.encounter(party)
"""
from .clock import DAWN, DAY, DUSK, NIGHT, PHASES, GameClock
from .rest import MANA_REGEN, REST_RULES, Ambush, RestResult, RestRules, ambush_chance, camp, mana_regen, sleep
from .services import CITY_ROOMS, ROOMS, Inn, Room, ServiceBook, Services, services_for, settlement_tier
from .shops import (SHOP_KINDS, Receipt, Shop, ShopError, ShopKind, pay, pool_gold, share_gold, shop_kind_of,
                    total_gold)

__all__ = [n for n in dir() if not n.startswith("_")]
