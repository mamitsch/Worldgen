"""Runs the stages in order. Each stage only reads what earlier stages wrote."""
from __future__ import annotations

import time

from .config import WorldConfig
from .model import World
from .stages import biomes, climate, danger, geology, history, hydrology, settlements, strongholds, tectonics

STAGES = [
    ("tectonics", tectonics.run),
    ("erosion", hydrology.erode),
    ("volcanoes", tectonics.place_volcanoes),
    ("climate", climate.run),
    ("hydrology", hydrology.run),
    ("biomes", biomes.run),
    ("geology", geology.run),
    ("history", history.run),
    ("settlements", settlements.run),
    ("danger", danger.run),
    ("strongholds", strongholds.run),
]


def generate_world(config: WorldConfig | None = None, verbose: bool = False, until: str | None = None, **overrides) -> World:
    config = config or WorldConfig(**overrides)
    if config.world_z > 65535 or config.z_sea >= config.world_z:
        raise ValueError("invalid vertical scale")
    world = World(config)
    world.timings = {}
    for name, stage in STAGES:
        t = time.perf_counter()
        stage(world)
        world.timings[name] = round(time.perf_counter() - t, 3)
        if verbose:
            print(f"  {name:<10} {world.timings[name]:6.2f}s")
        if name == until:
            break
    return world
