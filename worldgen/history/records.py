"""Objects the history stage writes besides sites, civilisations and events.

All cross references are integer ids into the lists of the World
(``world.figures[id]``, ``world.sites[id]`` ...), so the whole history is plain
data and exports to JSON without loss.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Figure:
    """A historical person. Only the notable are tracked, not the population."""
    id: int
    name: str
    meaning: str                    # what the name means in the figure's language
    race: str
    civ_id: int
    born: int
    role: str                       # ruler | consort | heir | noble | general | priest | prophet | scholar | artisan
    site_id: int | None = None      # home
    dynasty_id: int | None = None
    parents: list[int] = field(default_factory=list)
    children: list[int] = field(default_factory=list)
    spouse: int | None = None
    traits: list[str] = field(default_factory=list)
    titles: list[str] = field(default_factory=list)
    skill: float = 0.5
    renown: int = 0
    died: int | None = None
    death_cause: str = ""
    buried_at: int | None = None    # site id of the tomb
    events: list[int] = field(default_factory=list)


@dataclass
class Dynasty:
    id: int
    name: str
    meaning: str
    civ_id: int
    founder: int
    founded: int
    rulers: list[int] = field(default_factory=list)
    members: list[int] = field(default_factory=list)
    ended: int | None = None
    end_cause: str = ""


@dataclass
class Deity:
    id: int
    name: str
    epithet: str
    spheres: list[str]
    kind: str = "god"               # god | ancestor | machine_spirit | ancient


@dataclass
class Religion:
    id: int
    name: str
    deities: list[int]
    founded: int
    origin_civ: int
    origin_site: int | None = None
    founder: int | None = None      # prophet, for faiths born of a schism
    parent: int | None = None       # the faith it split from
    tenets: list[str] = field(default_factory=list)
    holy_site: int | None = None
    sites: int = 0                  # living sites that follow it at the end of history


@dataclass
class Artifact:
    id: int
    name: str
    meaning: str
    kind: str                       # weapon | armor | regalia | instrument | jewel | statue | device | relic
    material: str
    made: int
    maker: int | None               # figure id, None for works of the Ancients
    civ_id: int | None
    site_made: int | None
    powers: list[str] = field(default_factory=list)
    depicts: int | None = None      # event id shown in its decoration
    holder: int | None = None       # figure who carries it
    site_id: int | None = None      # where it lies when nobody carries it
    lost: bool = False              # lies in a ruin or a tomb
    history: list[tuple[int, str]] = field(default_factory=list)


@dataclass
class Book:
    id: int
    title: str
    native_title: str
    form: str                       # chronicle | biography | treatise | hymnal | epic | travelogue | law code ...
    subject_kind: str               # event | figure | deity | tech | route | war | dynasty | site
    subject_id: int | str | None
    author: int
    year: int
    civ_id: int
    language: str
    site_written: int
    copies: list[int] = field(default_factory=list)   # site ids that hold a copy, ruins included
    lost: bool = False              # no copy left in a living site
    destroyed: bool = False         # no copy left anywhere


@dataclass
class TradeRoute:
    id: int
    a: int                          # site ids
    b: int
    opened: int
    goods_ab: list[str]
    goods_ba: list[str]
    mode: str                       # land | sea
    path: list[tuple[int, int]]     # world tiles from a to b
    cost: float
    closed: int | None = None
    close_cause: str = ""


@dataclass
class War:
    id: int
    name: str
    attacker: int                   # civ ids
    defender: int
    start: int
    cause: str
    end: int | None = None
    outcome: str = ""
    battles: list[int] = field(default_factory=list)   # event ids
