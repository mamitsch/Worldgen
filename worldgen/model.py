"""Object model of a generated world.

The World holds
  * ``fields``  - 2D numpy arrays on the tile grid, indexed [y, x]
  * objects     - plates, volcanoes, rivers, lakes, regions, ley lines,
                  geological provinces, cavern layers, civilisations, sites, events
  * lazy views  - tile(x, y), column(x, y), chunk(cx, cy), voxel(gx, gy, z)

Voxels are never stored for the whole world. A chunk is a pure function of
(config, chunk coordinates) and is regenerated on demand.
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from functools import lru_cache

import numpy as np

from .config import WorldConfig

WATER_NONE, WATER_OCEAN, WATER_LAKE, WATER_RIVER = 0, 1, 2, 3
ALIGNMENT_NAMES = {-1: "evil", 0: "neutral", 1: "good"}


@dataclass
class Plate:
    id: int
    kind: str                       # "continental" | "oceanic"
    velocity: tuple[float, float]   # drift direction * speed (dx, dy)
    base_elevation: float
    area: int = 0


@dataclass
class Volcano:
    id: int
    x: int
    y: int
    name: str
    kind: str                       # "arc" | "rift" | "hotspot"


@dataclass
class River:
    id: int
    name: str
    path: list[tuple[int, int]]     # tiles from source to mouth
    discharge: float                # at the mouth
    tributary_of: int | None
    mouth: str                      # "ocean" | "lake" | "river" | "map_edge"
    levels: list[float] = field(default_factory=list)   # water level (m) at each path tile, never rising downstream


@dataclass
class Lake:
    id: int
    name: str
    tiles: list[tuple[int, int]]
    level_m: float


@dataclass
class Region:
    id: int
    name: str
    category: str
    tiles: int
    alignment: str
    savagery: float
    centroid: tuple[float, float]


@dataclass
class LeyNode:
    id: int
    x: int
    y: int
    name: str
    strength: float


@dataclass
class LeyLine:
    a: int
    b: int
    strength: float


@dataclass
class Layer:
    kind: str           # material class of the layer
    material: str
    fraction: float     # share of the rock column between soil and magma sea


@dataclass
class ResolvedLayer:
    z_top: int
    z_bottom: int
    kind: str
    material: str


@dataclass
class StrataColumn:
    x: int
    y: int
    province_id: int
    soil_material: str
    soil_thickness: int
    layers: list[Layer]         # top to bottom, fractions sum to 1

    def resolve(self, surface_z: int, z_bottom: int) -> list[ResolvedLayer]:
        """Concrete z-ranges for a given surface height (top to bottom)."""
        out = []
        rock_top = surface_z - self.soil_thickness
        if self.soil_thickness > 0:
            out.append(ResolvedLayer(surface_z, rock_top + 1, "soil", self.soil_material))
        span, acc = rock_top - z_bottom, 0.0
        top = rock_top
        for i, layer in enumerate(self.layers):
            acc += layer.fraction
            bottom = z_bottom + 1 if i == len(self.layers) - 1 else rock_top - int(round(acc * span)) + 1
            if bottom <= top:
                out.append(ResolvedLayer(top, bottom, layer.kind, layer.material))
                top = bottom - 1
        return out


@dataclass
class GeoProvince:
    id: int
    x: int
    y: int
    crust: str                      # "continental" | "oceanic"
    sedimentary: list[str]
    extrusive: str
    metamorphic: list[str]
    intrusive: str


@dataclass
class CavernLayer:
    id: int
    depth_below_sea: int            # nominal z-levels below sea level
    thickness: int
    openness: float                 # 0..1, share of the band that is open
    passage_scale: float            # horizontal feature size in voxels
    water: bool
    magma: bool = False
    flora: list[str] = field(default_factory=list)      # species growing on this layer's floors


@dataclass
class Aquifer:
    """A connected body of water-bearing ground on the world map."""
    id: int
    name: str
    kind: str                       # "soil" | "bedrock" | "karst"
    host: str                       # the permeable material that carries the water
    tiles: int
    heavy_fraction: float           # share of its tiles with a heavy (fast) flow
    mean_depth_z: float             # water table, z-levels below the surface
    centroid: tuple[float, float]


@dataclass
class Plant:
    """One tree, shrub, herb or cave fungus of a detailed area."""
    species: str
    kind: str
    x: int                          # global voxel coordinates of the voxel it stands in
    y: int
    z: int
    layer: int = 0                  # 0 = surface, 1..3 = cavern layer


@dataclass
class Creature:
    """One animal or monster of a detailed area."""
    species: str
    kind: str
    level: int                      # level of the species, 1 .. 20
    x: int                          # global voxel coordinates of the voxel it stands, swims or flies in
    y: int
    z: int
    layer: int = 0                  # 0 = surface, 1..3 = cavern layer
    group: str = ""                 # members of one pack share the group
    source: str = ""                # game the species comes from
    aspect: str = ""                # what its pack is steeped in, see ``data.aspects``; the life simulation fills it in


@dataclass
class Deposit:
    id: str
    mineral: str
    form: str                                    # vein | cluster | cluster_small | spire | lens | placer
    host: str
    center: tuple[int, int, int]                 # global voxel coordinates
    points: list[tuple[float, float, float]]     # polyline (vein/spire) or [center]
    radii: tuple[float, float, float]            # ellipsoid radii or (r, r, r) tube radius


@dataclass
class Site:
    id: int
    name: str
    kind: str                       # capital | city | town | village | fortress | temple | farm | mine | ruin | precursor_vault | lair | stronghold
    x: int
    y: int
    civ_id: int | None
    founded: int
    ruined: int | None = None
    population: int = 0
    notes: str = ""
    # --- history stage ---
    meaning: str = ""               # what the name means in the builders' language
    race: str = ""                  # people that built it
    style: str = ""                 # architecture family, see history/ruins.py
    original_kind: str = ""         # what a ruin used to be
    ruin_cause: str = ""            # razed | plague | arcane_surge | eruption | earthquake | flood | famine | beast | abandoned | cataclysm
    peak_population: int = 0
    defenses: int = 0               # 0 open .. 3 fortress
    resources: list[str] = field(default_factory=list)
    religion: int | None = None
    owners: list[tuple[int, int]] = field(default_factory=list)   # (year, civ id) each time it changed hands
    # --- settlements stage ---
    rank: str = ""                  # size of a living place: city | town | village | hamlet | stronghold
    subtype: str = ""               # what a village, farm or mine lives on: "grain farm", "iron mine", "fishing village" ...
    parent: int | None = None       # the town a village, farm or mine belongs to
    residents: dict[str, int] = field(default_factory=dict)       # race -> people; more than one race = a mixed place
    mixed: bool = False             # a sizeable part of the people belongs to other, compatible races
    quarter: str = ""               # how the town looks at the half peoples in their quarter: low | fair; "" = it has none
    rx: int = -1                    # region tile of the north-west corner of its ground (see layout.py)
    ry: int = -1
    extent: int = 1                 # side of its ground in region tiles


@dataclass
class Civilization:
    id: int
    name: str
    race: str
    founded: int
    capital: int | None = None
    sites: list[int] = field(default_factory=list)
    population: int = 0
    fallen: int | None = None       # year of collapse
    # --- history stage ---
    meaning: str = ""
    origin: str = "native"          # native | starfaring
    language: str = ""
    government: str = ""
    ruler_title: str = ""
    ruler: int | None = None        # figure id
    dynasty: int | None = None      # ruling dynasty, for hereditary governments
    rulers: list[int] = field(default_factory=list)
    religion: int | None = None     # state faith
    domains: list[str] = field(default_factory=list)      # themes that colour its myths, art and names
    techs: list[str] = field(default_factory=list)
    chances: dict[str, float] = field(default_factory=dict)   # yearly odds of events, moved by techs and events
    relations: dict[int, int] = field(default_factory=dict)   # civ id -> standing, negative is hostile
    wealth: int = 0
    peak_population: int = 0
    fall_cause: str = ""


@dataclass
class HistoricalEvent:
    year: int
    kind: str
    text: str
    civ_id: int | None = None
    site_id: int | None = None
    id: int = -1                    # index in world.events
    figures: list[int] = field(default_factory=list)
    other_civ: int | None = None
    war_id: int | None = None
    artifact_id: int | None = None
    cause: str = ""                 # the reason the chronicles give


@dataclass
class Tile:
    """Snapshot of everything known about one world tile."""
    x: int
    y: int
    elevation_m: float
    plate: int
    tectonic_stress: float
    volcanism: float
    temperature_c: float
    rainfall_mm: float
    drainage: float
    savagery: float
    arcane_flux: float
    alignment: str
    biome: str
    region: int
    water: str
    vegetation: float
    tree_cover: float
    wild_level: float
    water_table_z: float
    aquifer: str
    discharge: float
    province: int
    temp_summer_c: float = 0.0      # mean of the warm season
    temp_winter_c: float = 0.0      # mean of the cold season


@dataclass
class Voxel:
    x: int
    y: int
    z: int
    material: str
    cls: str


CHUNKS_KEPT = 160                       # chunks in memory at once (1.6 MB each): a cell and the ring around it are 144

class World:
    def __init__(self, config: WorldConfig):
        self.config = config
        self.fields: dict[str, np.ndarray] = {}
        self.plates: list[Plate] = []
        self.volcanoes: list[Volcano] = []
        self.rivers: list[River] = []
        self.lakes: list[Lake] = []
        self.regions: list[Region] = []
        self.ley_nodes: list[LeyNode] = []
        self.ley_lines: list[LeyLine] = []
        self.provinces: list[GeoProvince] = []
        self.caverns: list[CavernLayer] = []
        self.aquifers: list[Aquifer] = []
        self.civilizations: list[Civilization] = []
        self.sites: list[Site] = []
        self.hearts: list[tuple[int, int, int]] = []         # danger stage: (x, y, tier) of every peak of danger
        self.starts: list[tuple[int, int]] = []              # and the tiles a new party can begin in, best first
        self.events: list[HistoricalEvent] = []
        # history stage, see history/records.py
        self.figures: list = []
        self.dynasties: list = []
        self.deities: list = []
        self.religions: list = []
        self.artifacts: list = []
        self.books: list = []
        self.trade_routes: list = []
        self.wars: list = []
        self.languages: dict = {}
        # per tile: (x0, y0, x1, y1, discharge, level0_m, level1_m) of the river segments touching it
        self.river_segments: dict[tuple[int, int], list[tuple]] = {}
        self._columns: dict[tuple[int, int], StrataColumn] = {}
        self._chunks: dict[tuple[int, int], "object"] = {}
        self._deposit_cells: dict[tuple, list[Deposit]] = {}
        self._surface_cells: dict[tuple, list[Deposit]] = {}
        self._flora: dict[tuple[int, int], dict] = {}
        self._fauna: dict[tuple, list] = {}
        self._structures: dict[int, list] = {}
        self._plans: dict[int, object] = {}
        self._dungeons: dict[tuple, object] = {}
        self._entrances: dict[int, tuple[int, int]] = {}
        self._site_cells: dict[tuple[int, int], list[int]] | None = None

    # ------------------------------------------------------------ views ----
    @property
    def shape(self) -> tuple[int, int]:
        return self.config.height, self.config.width

    def tile(self, x: int, y: int) -> Tile:
        from .stages.biomes import Biome
        f = self.fields
        return Tile(
            x=x, y=y,
            elevation_m=round(float(f["elevation"][y, x]), 1),
            plate=int(f["plate"][y, x]),
            tectonic_stress=round(float(f["stress"][y, x]), 3),
            volcanism=round(float(f["volcanism"][y, x]), 1),
            temperature_c=round(float(f["temperature"][y, x]), 1),
            rainfall_mm=round(float(f["rainfall"][y, x]), 0),
            drainage=round(float(f["drainage"][y, x]), 1),
            savagery=round(float(f["savagery"][y, x]), 1),
            arcane_flux=round(float(f["arcane_flux"][y, x]), 1),
            alignment=ALIGNMENT_NAMES[int(f["alignment"][y, x])],
            biome=Biome(int(f["biome"][y, x])).name.lower(),
            region=int(f["region"][y, x]),
            water=("none", "ocean", "lake", "river")[int(f["water"][y, x])],
            vegetation=round(float(f["vegetation"][y, x]), 1),
            tree_cover=round(float(f["tree_cover"][y, x]), 1),
            wild_level=round(float(f["wild_level"][y, x]), 1),
            water_table_z=round(float(f["water_table"][y, x]), 1),
            aquifer=("none", "light", "heavy")[int(f["aquifer"][y, x])],
            discharge=round(float(f["discharge"][y, x]), 1),
            province=int(f["province"][y, x]),
            temp_summer_c=round(float(f["temp_summer"][y, x]), 1),
            temp_winter_c=round(float(f["temp_winter"][y, x]), 1),
        )

    def column(self, x: int, y: int) -> StrataColumn:
        key = (x, y)
        if key not in self._columns:
            from .stages.geology import build_column
            self._columns[key] = build_column(self, x, y)
        return self._columns[key]

    def flora(self, x: int, y: int) -> dict:
        """Plant species of a world tile: {"tree": [(species, share), ...], "undergrowth": [...]}."""
        key = (x, y)
        if key not in self._flora:
            from .stages.vegetation import tile_flora
            self._flora[key] = tile_flora(self, x, y)
        return self._flora[key]

    def fauna(self, x: int, y: int, level: float | None = None) -> dict:
        """Creatures of a world tile: {"land": [(species, share), ...], "air", "water", "cavern1" ...}.

        ``level`` is the level of the place; without it the tile's own wild level is used.
        Cavern layers lie ``cavern_level_step`` levels higher each.
        """
        from .stages import fauna
        level = float(self.fields["wild_level"][y, x]) if level is None else level
        step = self.config.cavern_level_step
        return {s: fauna.tile_fauna(self, x, y, min(20.0, level + step * fauna._LAYER[s]), s) for s in fauna.STREAMS}

    def chunk(self, cx: int, cy: int):
        if self.config.wrap_x:
            cx %= self.config.region_width
        key = (cx, cy)
        chunk = self._chunks.pop(key, None)
        if chunk is None:
            from .voxel import generate_chunk
            chunk = generate_chunk(self, cx, cy)
            while len(self._chunks) >= CHUNKS_KEPT:
                self._chunks.pop(next(iter(self._chunks)))
        self._chunks[key] = chunk                          # most recently used last
        return chunk

    def has_chunk(self, cx: int, cy: int) -> bool:
        """True if ``chunk`` would answer at once."""
        return (cx % self.config.region_width if self.config.wrap_x else cx, cy) in self._chunks

    def area(self, rx: int, ry: int, width: int | None = None, height: int | None = None,
             level: float | None = None, haven=None):
        """Start area of ``width x height`` region tiles with its north-west corner at (rx, ry).

        ``level`` is the monster level of the cell (1 .. 20): None = ``config.start_level``,
        0 = the wild level of the land. ``haven`` tames the land around one spot, whatever
        cell it lies in; give neighbouring cells the same one. See ``stages/fauna.py``.
        """
        from .voxel import generate_area
        return generate_area(self, rx, ry, width, height, level, haven)

    def area_of_tile(self, x: int, y: int, width: int | None = None, height: int | None = None,
                     level: float | None = None):
        """Start area centred in a world tile."""
        c = self.config
        width = width or c.embark_size
        height = height or width
        n = c.region_tiles_per_world_tile
        rx = x * n + (n - width) // 2
        if not c.wrap_x:
            rx = min(max(0, rx), c.region_width - width)
        ry = min(max(0, y * n + (n - height) // 2), c.region_height - height)
        return self.area(rx, ry, width, height, level)

    def chunk_of_tile(self, x: int, y: int):
        """Chunk at the centre of a world tile."""
        c = self.config
        g = (x * c.voxels_per_tile + c.voxels_per_tile // 2, y * c.voxels_per_tile + c.voxels_per_tile // 2)
        return self.chunk(g[0] // c.chunk_size, g[1] // c.chunk_size)

    def voxel(self, gx: int, gy: int, z: int) -> Voxel:
        s = self.config.chunk_size
        if self.config.wrap_x:
            gx %= self.config.world_voxels_x
        return self.chunk(gx // s, gy // s).voxel(gx % s, gy % s, z)

    def language(self, key: str):
        """Language of a people (race key); created on first use, stable per seed."""
        if key not in self.languages:
            from .language import Language
            self.languages[key] = Language(self.config.seed, key, eastern=self.config.eastern)
        return self.languages[key]

    def site_plan(self, site_id: int):
        """Floor plan of a site or ruin, computed on demand from its history and then kept. Do not change it."""
        if site_id not in self._plans:
            from .history.ruins import build_plan
            if self.sites[site_id].kind == "lair":
                raise ValueError(f"{self.sites[site_id].name} is a hole in the wilds: it has no plan")
            self._plans[site_id] = build_plan(self, self.sites[site_id])
        return self._plans[site_id]

    def dungeon(self, site_id: int, surface_level: int | None = None):
        """The dungeon of a ruin, vault or town, see ``worldgen.dungeon``; ``surface_level`` None = wild level."""
        key = (site_id, surface_level)
        if key not in self._dungeons:
            from .dungeon import site_dungeon
            self._dungeons[key] = site_dungeon(self, self.sites[site_id], surface_level)
        return self._dungeons[key]

    def structures(self, site_id: int) -> list:
        """Buildings, walls, fields and ponds of a site in world voxel coordinates, see layout.py."""
        from .layout import site_structures
        return site_structures(self, self.sites[site_id])

    def structures_in(self, gx0: int, gy0: int, gx1: int, gy1: int, level: int | None = None) -> list:
        """Structures touching the voxel rectangle [gx0, gx1) x [gy0, gy1); ``level`` 0 = on the ground."""
        from .layout import structures_in
        return structures_in(self, gx0, gy0, gx1, gy1, level)

    def settlements_of(self, site_id: int) -> list[Site]:
        """Villages, farms and mines that belong to a town."""
        return [s for s in self.sites if s.parent == site_id]

    # ---------------------------------------------------------- summary ----
    def summary(self) -> dict:
        from .stages.biomes import Biome
        f = self.fields
        land = ~f["ocean"]
        biomes, counts = np.unique(f["biome"], return_counts=True)
        return {
            "seed": self.config.seed,
            "size": [self.config.width, self.config.height],
            "land_fraction": round(float(land.mean()), 3),
            "highest_m": round(float(f["elevation"].max())),
            "deepest_m": round(float(f["elevation"].min())),
            "plates": len(self.plates), "volcanoes": len(self.volcanoes),
            "rivers": len(self.rivers), "lakes": len(self.lakes), "regions": len(self.regions),
            "ley_nodes": len(self.ley_nodes), "provinces": len(self.provinces), "aquifers": len(self.aquifers),
            "civilizations": len(self.civilizations),
            "fallen_civilizations": sum(1 for c in self.civilizations if c.fallen is not None),
            "sites": len(self.sites), "ruins": sum(1 for s in self.sites if s.ruined is not None),
            "living_sites": {k: sum(1 for s in self.sites if s.ruined is None and s.kind == k)
                             for k in ("capital", "city", "town", "village", "fortress", "temple", "farm", "mine",
                                       "stronghold")},
            "mixed_sites": sum(1 for s in self.sites if s.mixed),
            "events": len(self.events),
            "figures": len(self.figures), "dynasties": len(self.dynasties), "religions": len(self.religions),
            "artifacts": len(self.artifacts), "books": len(self.books),
            "trade_routes": len(self.trade_routes), "wars": len(self.wars),
            "biomes": {Biome(int(b)).name.lower(): int(n) for b, n in zip(biomes, counts)},
        }
