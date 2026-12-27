"""World generation parameters. One seed + one config = one world."""
from __future__ import annotations

from dataclasses import dataclass, asdict, replace

# Dwarf Fortress world sizes (world tiles per side) and how the feature counts scale with them
WORLD_SIZES = {"pocket": 17, "smaller": 33, "small": 65, "medium": 129, "large": 257}


@dataclass(frozen=True)
class WorldConfig:
    seed: int = 1
    # --- world map (tiles) ---
    width: int = 129
    height: int = 129
    # --- tectonics ---
    n_plates: int = 18
    continental_fraction: float = 0.40   # share of plates' area that is continental crust
    ocean_fraction: float = 0.64         # share of tiles below sea level
    wrap_x: bool = True                  # planet: the east edge continues at the west edge (cylindrical map)
    ocean_edges: bool = True             # push the open map borders (the polar rows on a planet) below sea level
    max_height_m: float = 6000.0
    max_depth_m: float = 4000.0
    n_hotspots: int = 4
    erosion_iterations: int = 10
    # --- climate ---
    lat_north: float = 75.0              # latitude of the top map row (degrees); the poles lie beyond the map
    lat_south: float = -75.0             # latitude of the bottom map row
    axial_tilt_deg: float = 23.5         # tilt of the planet's axis against its orbit: sets the insolation of every
    #                                      latitude and the strength of the seasons (0 = no seasons, > 54 = hot poles)
    equator_temp_c: float = 28.0         # annual mean at sea level that an Earth-like tilt gives the equator ...
    pole_temp_c: float = -20.0           # ... and the pole; other tilts move both through the insolation
    season_strength: float = 1.0         # scales the summer/winter swing
    lapse_rate_c_per_km: float = 6.5
    # --- hydrology ---
    river_threshold: float = 12.0        # accumulated rainfall (tile-metres/yr) to count as a river
    lake_min_depth_m: float = 10.0
    # --- magic ---
    n_ley_nodes: int = 9
    # --- geology ---
    province_area: int = 140             # average tiles per geological province
    mineral_scarcity: float = 1.0        # >1 = rarer deposits, <1 = richer
    mineral_richness: float = 0.5        # share of the tried sites in rock that become a deposit (world average)
    surface_resources: float = 1.0       # density of clay pits, bog iron, salt flats, placers ...
    aquifer_min_moisture: float = 14.0   # DF moisture (0-100) a tile needs to recharge an aquifer
    # --- vegetation ---
    vegetation_density: float = 1.0      # scales the number of plants placed in detailed areas
    # --- fauna ---
    fauna_density: float = 1.0           # scales the number of creature packs placed in detailed areas
    starter_packs: int = 10              # weak hostile packs a tame cell has at least, so that a new party finds fights
    #                                      it can win; see ``stages/fauna.starter_packs``
    start_level: float = 1.0             # level of a start area that is not given one (1 = harmless, 20 = deadliest)
    level_edge_band: float = 0.6         # share of the way from the edge to the middle over which a cell's level
    #                                      blends into the wild level of the land around it
    wild_level_min: float = 3.0          # wildness of tame, neutral, unmagical land, before the danger zones
    danger_zones: bool = True            # lay out danger tiers 1 to 9, see ``stages/danger.py``. False: the monster level
    #                                      follows the wildness of the land alone, as in worlds made before the zones
    cavern_level_step: float = 2.0       # levels added per cavern layer below the surface
    wizardry_share: float = 1.0          # weight of the creatures with ids 300 to 399 (once from Wizardry) against the others
    # --- voxel scale ---
    # Dwarf Fortress scale: world tile -> 16 x 16 region tiles -> 48 x 48 voxel columns each.
    region_tiles_per_world_tile: int = 16
    region_tile_voxels: int = 48         # one region tile is one chunk
    embark_size: int = 4                 # default start area: 4 x 4 region tiles (DF default embark)
    max_area_size: int = 16              # largest start area, in region tiles per side (DF maximum)
    world_z: int = 352                   # total z-levels
    z_sea: int = 160                     # z-level of the sea surface
    meters_per_z: float = 40.0           # vertical compression of the macro relief
    z_magma: int = 12                    # nominal top of the magma sea
    # --- history (preliminary stage) ---
    history_years: int = 250
    n_civilizations: int = 8
    eastern: bool = True                 # peoples speak the tongues of the eastern world; False: as in worlds made before it
    retired_peoples: bool = False        # the peoples of ``races.RETIRED`` may found realms, as in worlds made before they left
    courts: bool = True                  # realms are those of ``races.COURTS``, and there may be several of a people; False: every
    #                                      older people may found one, as in worlds made before the bloodlines
    halves: bool = True                  # half peoples live in mixed towns, in quarters of their own, and the peoples think of each other
    #                                      as in ``relations.REGARD``; False: as in worlds made before that
    n_precursor_sites: int = 10
    # --- settlements ---
    settlement_density: float = 1.0      # scales the number of villages, farms and mines around a town
    mixing: float = 1.0                  # scales how many people of compatible races live in each other's towns
    city_population: int = 2500          # a place with at least this many people is a city
    town_population: int = 500           # ... a town; smaller places are villages

    @property
    def chunk_size(self) -> int:
        return self.region_tile_voxels

    @property
    def voxels_per_tile(self) -> int:
        return self.region_tiles_per_world_tile * self.region_tile_voxels

    @property
    def world_voxels_x(self) -> int:
        return self.width * self.voxels_per_tile

    @property
    def region_width(self) -> int:
        """World width in region tiles."""
        return self.width * self.region_tiles_per_world_tile

    @property
    def region_height(self) -> int:
        return self.height * self.region_tiles_per_world_tile

    @classmethod
    def preset(cls, size: str | int = "medium", seed: int = 1, **overrides) -> "WorldConfig":
        """Config for a Dwarf Fortress world size ("pocket" ... "large") or any side length.

        Counts of plates, hotspots, ley nodes and peoples grow with the map so that a
        pocket world is not shredded into 14 plates and a large one is not empty.
        """
        side = WORLD_SIZES[size] if isinstance(size, str) else int(size)
        k = side / 129.0
        scaled = dict(
            width=side, height=side,
            n_plates=max(4, round(18 * k ** 0.75)),
            n_hotspots=max(1, round(4 * k)),
            n_ley_nodes=max(3, round(9 * k ** 0.75)),
            n_civilizations=max(2, round(8 * k ** 0.75)),
            n_precursor_sites=max(2, round(10 * k ** 0.75)),
            river_threshold=round(12.0 * min(1.0, max(0.3, k ** 0.5)), 1),   # small maps have short catchments
        )
        scaled.update(overrides)
        return cls(seed=seed, **scaled)

    def with_(self, **changes) -> "WorldConfig":
        return replace(self, **changes)

    def to_dict(self) -> dict:
        d = asdict(self)
        d.update(voxels_per_tile=self.voxels_per_tile, chunk_size=self.chunk_size)
        return d
