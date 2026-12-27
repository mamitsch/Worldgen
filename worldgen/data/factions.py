"""Sects and organizations: whom a party can work for, join and rise in.

Both follow the same rules (``play.reputation``). A sect teaches a way of cultivation, an organization runs a trade; a
party can belong to one of each. Every one is aligned with a people of ``PEOPLES``, so its favour moves that of the people.

``perk`` is what membership gives, the more the higher the rank:

    a kind of shop, "inn", "temple", "school"      cheaper there, everywhere in the world
    "sell"      shops pay more          "stone"     lower tolls at array stones
    "bounty"    more gold for the kinds of quest in ``work``, from whomever
    "trust"     strangers mind the blood of the party less
"""
from __future__ import annotations

from dataclasses import dataclass

SECT, ORGANIZATION = "sect", "organization"


@dataclass(frozen=True)
class Faction:
    key: str
    name: str
    kind: str                       # SECT or ORGANIZATION
    people: str                     # see ``play.reputation.PEOPLES``
    text: str                       # who they are, one sentence
    perk: str
    work: tuple[str, ...]           # kinds of quest its hall gives out, see ``quests.BOARD_KINDS``
    rival: str = ""                 # goes both ways

    @property
    def called(self) -> str:
        return "the " + self.name


_F = Faction
FACTIONS: tuple[Faction, ...] = (
    _F("golden_bell", "Golden Bell Monastery", SECT, "human", "Monks who train fist and staff and shield the weak.",
       "temple", ("clear", "cull"), "yellow_springs"),
    _F("cloud_sword", "Cloud Sword Sect", SECT, "human", "Proud sword cultivators who seek the Dao in the duel.",
       "school", ("hunt", "clear"), "nine_tails"),
    _F("iron_bone", "Iron Bone Mountain", SECT, "dwarf", "Body cultivators who temper themselves like ore.",
       "armor", ("ore", "hunt"), "moon_mirror"),
    _F("nine_herbs", "Valley of Nine Herbs", SECT, "elf", "Healers and pill makers, keepers of old gardens.",
       "alchemist", ("plants", "fetch")),
    _F("moon_mirror", "Moon Mirror Court", SECT, "elf", "Masters of illusion and of the soul.",
       "magic", ("relic", "plants"), "iron_bone"),
    _F("nine_tails", "Court of Nine Tails", SECT, "yao", "Fox envoys who make Yao welcome among strangers.",
       "trust", ("letter", "relic"), "cloud_sword"),
    _F("thousand_beasts", "League of a Thousand Beasts", SECT, "yao", "Trackers who hunt beside beasts, never against their will.",
       "bounty", ("hunt", "cull")),
    _F("yellow_springs", "Order of the Yellow Springs", SECT, "half", "They bury the forgotten and know the roads of the dead.",
       "stone", ("clear", "relic"), "golden_bell"),
    _F("star_forge", "Starfire Forge", ORGANIZATION, "dwarf", "The guild of weapon smiths, jealous of its secrets.",
       "weapons", ("ore", "fetch"), "black_feather"),
    _F("jade_scale", "Trading House of the Jade Scale", ORGANIZATION, "human", "Auctions, loans and the best prices for loot.",
       "sell", ("letter", "fetch"), "empty_bowl"),
    _F("black_feather", "Black Feather Network", ORGANIZATION, "elf", "Quiet people who know things and pay to know more.",
       "bounty", ("letter", "relic"), "star_forge"),
    _F("red_lantern", "Red Lantern Escort", ORGANIZATION, "yao", "Caravan guards with a lamp in every inn.",
       "inn", ("cull", "letter")),
    _F("empty_bowl", "Brotherhood of the Empty Bowl", ORGANIZATION, "half", "Beggars and outcasts who look after their own.",
       "general", ("letter", "hunt"), "jade_scale"),
)
FACTION_BY_KEY = {f.key: f for f in FACTIONS}

# what a rank is called, from the lowest
RANKS = {SECT: ("Outer Disciple", "Inner Disciple", "Core Disciple", "Elder"),
         ORGANIZATION: ("Associate", "Trusted Hand", "Partner", "Councillor")}
